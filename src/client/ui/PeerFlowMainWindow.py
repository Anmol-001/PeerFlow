"""Modern PeerFlow Main Application Shell for PyQt5."""

import logging
import os
import pickle
import socket
import sys
import time
from datetime import datetime
from pathlib import Path
from pprint import pformat
from typing import Any

import msgpack

# PyQt5 Imports
from PyQt5.QtCore import (
    QCoreApplication,
    QMetaObject,
    QMutex,
    QObject,
    QRunnable,
    QSize,
    Qt,
    QThread,
    QThreadPool,
    pyqtSignal,
)
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
    QLabel,
)

# Ensure parent search paths
src_dir = Path(__file__).resolve().parent.parent.parent
client_dir = Path(__file__).resolve().parent.parent
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))
if str(client_dir) not in sys.path:
    sys.path.insert(0, str(client_dir))

# Shell Components & Pages
from ui.components.sidebar import SidebarWidget
from ui.components.topbar import TopBarWidget
from ui.ErrorDialog import Ui_ErrorDialog
from ui.pages import (
    DashboardPage,
    MessagesPage,
    NetworkPage,
    SearchPage,
    SettingsPage,
    TransfersPage,
)
from ui.SettingsDialog import Ui_SettingsDialog
from ui.theme import ThemeColors, ThemeMetrics, get_app_stylesheet

# Existing Backend Utilities & Types
from utils.constants import (
    CLIENT_RECV_PORT,
    CLIENT_SEND_PORT,
    DIRECT_TEMP_FOLDER_PATH,
    FILE_BUFFER_LEN,
    FMT,
    HEADER_MSG_LEN,
    HEADER_TYPE_LEN,
    HEARTBEAT_TIMER,
    ONLINE_TIMEOUT,
    SERVER_RECV_PORT,
    TEMP_FOLDER_PATH,
    USER_SETTINGS_PATH,
)
from utils.exceptions import ExceptionCode, RequestException
from utils.helpers import (
    generate_transfer_progress,
    get_directory_size,
    get_file_hash,
    get_files_in_dir,
    get_unique_filename,
)
from utils.socket_functions import get_self_ip, recvall, request_ip, request_uname, update_share_data
from utils.types import (
    CompressionMethod,
    DirData,
    FileMetadata,
    FileRequest,
    HeaderCode,
    ItemSearchResult,
    Message,
    ProgressBarData,
    TransferProgress,
    TransferStatus,
    UpdateHashParams,
    UserSettings,
)

# Global variables preserved from DrizzleMainWindow
CLIENT_IP = get_self_ip()
client_send_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
client_recv_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

# Socket options
try:
    client_send_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    client_recv_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    client_send_socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    client_recv_socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
except Exception:
    pass

# State mappings
connected_sockets = [client_recv_socket]
uname_to_status: dict[str, float] = {}
messages_store: dict[str, list[Message]] = {}
selected_uname: str = ""
selected_file_items: list[DirData] = []
self_uname: str = ""
transfer_progress: dict[Path, TransferProgress] = {}
dir_progress: dict[Path, Any] = {}
user_settings: UserSettings = {}
uname_to_ip: dict[str, str] = {}
ip_to_uname: dict[str, str] = {}
error_dialog_is_open = False
server_socket_mutex = QMutex()


class HeartbeatWorker(QObject):
    """Periodically sends heartbeat requests to the server and signals updated status."""

    update_status = pyqtSignal(dict)
    connection_lost = pyqtSignal(str)

    def run(self):
        global client_send_socket, server_socket_mutex
        heartbeat = HeaderCode.HEARTBEAT_REQUEST.value.encode(FMT)
        import msgpack

        while True:
            try:
                server_socket_mutex.lock()
                client_send_socket.send(heartbeat)
                msg_type = recvall(client_send_socket, HEADER_TYPE_LEN).decode(FMT)
                if msg_type == HeaderCode.HEARTBEAT_REQUEST.value:
                    length = int(recvall(client_send_socket, HEADER_MSG_LEN).decode(FMT))
                    new_status = msgpack.unpackb(recvall(client_send_socket, length))
                    server_socket_mutex.unlock()
                    self.update_status.emit(new_status)
                else:
                    server_socket_mutex.unlock()
                    logging.warning(f"Unexpected heartbeat response header: {msg_type}")
            except Exception as e:
                try:
                    server_socket_mutex.unlock()
                except Exception:
                    pass
                logging.error(f"Heartbeat communication error: {e}")
                self.connection_lost.emit(str(e))
                break
            time.sleep(HEARTBEAT_TIMER)


def resolve_shared_path(share_folder: str | Path, requested: str) -> Path:
    """Resolves a path requested by a peer to a location inside the share folder.

    Raises
    ------
    RequestException
        With code BAD_REQUEST if the path points outside the share folder (e.g. "../" or an absolute path).
    """
    share_root = Path(share_folder).resolve()
    target = (share_root / requested).resolve()
    if target != share_root and share_root not in target.parents:
        raise RequestException(f"Requested path {requested} is outside the share folder", ExceptionCode.BAD_REQUEST)
    return target


def send_peer_error(sock: socket.socket, exception: RequestException) -> None:
    """Sends an ERROR response to a peer, in the format RequestFileWorker expects."""
    exc_data = msgpack.packb(exception, default=RequestException.to_dict, use_bin_type=True)
    header = f"{HeaderCode.ERROR.value}{len(exc_data):<{HEADER_MSG_LEN}}".encode(FMT)
    sock.sendall(header + exc_data)


class HandleFileRequestWorker(QRunnable):
    """Sends a shared file to a peer that requested it, over a new connection to the port the peer opened."""

    def __init__(
        self,
        filepath: Path,
        share_root: Path,
        requester: tuple[str, int],
        request_hash: bool,
        resume_offset: int,
    ) -> None:
        super().__init__()
        self.filepath = filepath
        self.share_root = share_root
        self.requester = requester
        self.request_hash = request_hash
        self.resume_offset = resume_offset

    def run(self) -> None:
        global client_send_socket, server_socket_mutex

        file_send_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            file_send_socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            file_send_socket.setsockopt(socket.IPPROTO_IP, socket.IP_TOS, 0x10 | 0x08)
            if hasattr(socket, "SO_PRIORITY"):
                file_send_socket.setsockopt(socket.SOL_SOCKET, socket.SO_PRIORITY, 0x06)
        except OSError:
            pass

        try:
            file_send_socket.connect(self.requester)

            file_hash = get_file_hash(str(self.filepath)) if self.request_hash else None
            rel_path = self.filepath.relative_to(self.share_root).as_posix()
            metadata: dict[str, Any] = {
                "path": rel_path,
                "size": self.filepath.stat().st_size,
                "hash": file_hash,
                "compression": CompressionMethod.NONE.value,
            }
            metadata_bytes = msgpack.packb(metadata)
            header = f"{HeaderCode.DIRECT_TRANSFER.value}{len(metadata_bytes):<{HEADER_MSG_LEN}}".encode(FMT)

            with self.filepath.open(mode="rb") as file_to_send:
                file_send_socket.sendall(header + metadata_bytes)
                # socket.sendfile uses os.sendfile where available and falls back to send() elsewhere
                file_send_socket.sendfile(file_to_send, self.resume_offset)
            logging.info(f"Sent {rel_path} to {self.requester[0]} (from offset {self.resume_offset})")

            if file_hash:
                # The server did not have this file's hash yet, so share it for future integrity checks
                update_hash_params: UpdateHashParams = {"filepath": rel_path, "hash": file_hash}
                update_hash_bytes = msgpack.packb(update_hash_params)
                update_hash_header = f"{HeaderCode.UPDATE_HASH.value}{len(update_hash_bytes):<{HEADER_MSG_LEN}}"
                server_socket_mutex.lock()
                try:
                    client_send_socket.sendall(update_hash_header.encode(FMT) + update_hash_bytes)
                except OSError as e:
                    # The file itself was delivered; only the server-side hash index is out of date
                    logging.warning(f"Sent {rel_path}, but could not update its hash on the server: {e}")
                finally:
                    server_socket_mutex.unlock()
        except Exception as e:
            logging.exception(f"Failed to send {self.filepath} to {self.requester}: {e}")
        finally:
            file_send_socket.close()


class ReceiveHandler(QObject):
    """Listens for incoming peer direct messages and file transfers."""

    message_received = pyqtSignal(dict)
    file_incoming = pyqtSignal(tuple)

    def handle_file_request(self, sock: socket.socket, peer_ip: str, file_request: FileRequest) -> None:
        """Validates a peer's file request, then acknowledges it and starts sending, or replies with an error."""
        global user_settings, client_send_socket, server_socket_mutex

        share_folder = user_settings.get("share_folder_path", "")
        try:
            if not share_folder:
                raise RequestException("This peer has no share folder configured", ExceptionCode.NOT_FOUND)
            requested = resolve_shared_path(share_folder, file_request["filepath"])
            if requested.is_dir():
                raise RequestException(
                    f"{file_request['filepath']} is a directory, not a file", ExceptionCode.BAD_REQUEST
                )
            if not requested.is_file():
                # Our index on the server is stale, so refresh it before rejecting
                server_socket_mutex.lock()
                try:
                    update_share_data(Path(share_folder), client_send_socket)
                except Exception as e:
                    logging.error(f"Could not refresh share data on server: {e}")
                finally:
                    server_socket_mutex.unlock()
                raise RequestException(
                    f"Requested file {file_request['filepath']} is not available", ExceptionCode.NOT_FOUND
                )
        except RequestException as e:
            logging.warning(f"Rejected file request from {peer_ip}: {e.msg}")
            send_peer_error(sock, e)
            return

        # Acknowledge, then stream the file on a worker thread so the receive loop stays responsive
        sock.sendall(HeaderCode.FILE_REQUEST.value.encode(FMT))
        worker = HandleFileRequestWorker(
            requested,
            Path(share_folder).resolve(),
            (peer_ip, int(file_request["port"])),
            bool(file_request.get("request_hash")),
            int(file_request.get("resume_offset") or 0),
        )
        QThreadPool.globalInstance().start(worker)
        logging.debug(f"Serving {file_request['filepath']} to {peer_ip}")

    def run(self):
        import select

        global client_recv_socket, connected_sockets, ip_to_uname, server_socket_mutex, client_send_socket
        try:
            client_recv_socket.listen(5)
        except Exception:
            pass

        while True:
            try:
                read_sockets, _, _ = select.select(connected_sockets, [], [], 1.0)
                for sock in read_sockets:
                    if sock == client_recv_socket:
                        peer_socket, peer_addr = client_recv_socket.accept()
                        try:
                            # Cache the username if missing
                            if ip_to_uname.get(peer_addr[0]) is None:
                                server_socket_mutex.lock()
                                peer_uname = request_uname(peer_addr[0], client_send_socket)
                                server_socket_mutex.unlock()
                                if peer_uname:
                                    ip_to_uname[peer_addr[0]] = peer_uname
                        except Exception as e:
                            logging.error(f"Error fetching peer username: {e}")
                        connected_sockets.append(peer_socket)
                        logging.debug(f"Accepted direct peer connection from {peer_addr}")
                    else:
                        try:
                            peer_ip = sock.getpeername()[0]
                            username = ip_to_uname.get(peer_ip, "Unknown Peer")
                            
                            header_type = sock.recv(HEADER_TYPE_LEN).decode(FMT)
                            if not header_type:
                                connected_sockets.remove(sock)
                                sock.close()
                                continue
                            if header_type == HeaderCode.MESSAGE.value:
                                length = int(recvall(sock, HEADER_MSG_LEN).decode(FMT))
                                msg_content = recvall(sock, length).decode(FMT)
                                self.message_received.emit({"sender": username, "content": msg_content})
                            elif header_type == HeaderCode.FILE_REQUEST.value:
                                length = int(recvall(sock, HEADER_MSG_LEN).decode(FMT))
                                file_request: FileRequest = msgpack.unpackb(recvall(sock, length))
                                self.handle_file_request(sock, peer_ip, file_request)
                            else:
                                raise RequestException(
                                    f"Unsupported header [{header_type}] from {peer_ip}",
                                    ExceptionCode.INVALID_HEADER,
                                )
                        except Exception as e:
                            logging.error(f"Error handling peer socket: {e}")
                            if sock in connected_sockets:
                                connected_sockets.remove(sock)
                            sock.close()
            except Exception as e:
                logging.debug(f"Receive loop idle/error: {e}")
                time.sleep(1)


class SearchWorkerSignals(QObject):
    """Signals emitted by SearchWorker."""
    results_ready = pyqtSignal(list)
    error_occurred = pyqtSignal(str)


class SearchWorker(QRunnable):
    """Executes network file search query asynchronously on thread pool."""

    def __init__(self, query: str):
        super().__init__()
        self.query = query
        self.signals = SearchWorkerSignals()

    def run(self):
        global client_send_socket, server_socket_mutex
        import msgpack

        try:
            query_bytes = self.query.encode(FMT)
            header = f"{HeaderCode.FILE_SEARCH.value}{len(query_bytes):<{HEADER_MSG_LEN}}".encode(FMT)
            server_socket_mutex.lock()
            client_send_socket.send(header + query_bytes)
            res_header = client_send_socket.recv(HEADER_TYPE_LEN).decode(FMT)
            res_len = int(client_send_socket.recv(HEADER_MSG_LEN).decode(FMT).strip())

            if res_header == HeaderCode.FILE_SEARCH.value:
                res_data: list[ItemSearchResult] = msgpack.unpackb(recvall(client_send_socket, res_len))
                server_socket_mutex.unlock()
                self.signals.results_ready.emit(res_data)
            elif res_header == HeaderCode.ERROR.value:
                err = msgpack.unpackb(
                    client_send_socket.recv(res_len),
                    object_hook=RequestException.from_dict,
                    raw=False,
                )
                server_socket_mutex.unlock()
                self.signals.error_occurred.emit(err.msg if hasattr(err, "msg") else "Search error")
            else:
                server_socket_mutex.unlock()
                self.signals.error_occurred.emit(f"Invalid server header: {res_header}")
        except Exception as e:
            try:
                server_socket_mutex.unlock()
            except Exception:
                pass
            logging.error(f"SearchWorker execution error: {e}")
            self.signals.error_occurred.emit(str(e))


class TransferSignals(QObject):
    """Signals for file and directory transfer tracking."""
    dir_progress_update = pyqtSignal(tuple)
    file_download_complete = pyqtSignal(Path)
    file_progress_update = pyqtSignal(Path)
    pause_download = pyqtSignal(Path)
    receiving_new_file = pyqtSignal(tuple)
    resume_download = pyqtSignal(Path)
    start_download = pyqtSignal(dict)
    # (temp_path, parent_dir or None, reason)
    download_failed = pyqtSignal(tuple)


class RequestFileWorker(QRunnable):
    """Requests and downloads file items from peer node over direct socket connection."""

    # How long to wait for the sharing peer to connect back / send more data before giving up
    PEER_TIMEOUT_SECONDS = 60

    def __init__(self, file_item: DirData, peer_ip: str, sender: str, parent_dir: Path | None) -> None:
        super().__init__()
        self.file_item = file_item
        self.peer_ip = peer_ip
        self.sender = sender
        self.parent_dir = parent_dir
        self.signals = TransferSignals()
        self.client_peer_socket: socket.socket | None = None

    def _report_failure(self, temp_path: Path, reason: str) -> None:
        """Marks the transfer as failed and tells the UI why, instead of leaving it stuck at 'Downloading'."""
        global transfer_progress
        logging.error(f"Download of {self.file_item.get('path')} from {self.sender} failed: {reason}")
        progress = transfer_progress.setdefault(temp_path, {"progress": 0, "status": TransferStatus.FAILED})
        progress["status"] = TransferStatus.FAILED
        self.signals.download_failed.emit((temp_path, self.parent_dir, reason))

    def run(self) -> None:
        global transfer_progress, user_settings
        import hashlib
        import shutil

        temp_path = TEMP_FOLDER_PATH / self.sender / self.file_item["path"]
        file_recv_socket: socket.socket | None = None
        sender_sock: socket.socket | None = None

        try:
            self.client_peer_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.client_peer_socket.settimeout(self.PEER_TIMEOUT_SECONDS)
            self.client_peer_socket.connect((self.peer_ip, CLIENT_RECV_PORT))

            file_recv_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            file_recv_socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            try:
                file_recv_socket.setsockopt(socket.IPPROTO_IP, socket.IP_TOS, 0x10 | 0x08)
                if hasattr(socket, "SO_PRIORITY"):
                    file_recv_socket.setsockopt(socket.SOL_SOCKET, socket.SO_PRIORITY, 0x06)
            except OSError:
                pass

            file_recv_socket.bind(("", 0))
            file_recv_socket.listen()
            file_recv_socket.settimeout(self.PEER_TIMEOUT_SECONDS)
            file_recv_port = file_recv_socket.getsockname()[1]

            offset = 0
            if temp_path.exists():
                offset = temp_path.stat().st_size

            is_tiny_file = (self.file_item.get("size") or 0) <= FILE_BUFFER_LEN
            request_hash = self.file_item.get("hash") is None and not is_tiny_file
            file_request = {
                "port": file_recv_port,
                "filepath": self.file_item["path"],
                "request_hash": request_hash,
                "resume_offset": offset,
            }
            file_req_bytes = msgpack.packb(file_request)
            file_req_header = f"{HeaderCode.FILE_REQUEST.value}{len(file_req_bytes):<{HEADER_MSG_LEN}}".encode(FMT)
            self.client_peer_socket.sendall(file_req_header + file_req_bytes)
            res_type = self.client_peer_socket.recv(HEADER_TYPE_LEN).decode(FMT)

            if res_type == HeaderCode.ERROR.value:
                res_len = int(recvall(self.client_peer_socket, HEADER_MSG_LEN).decode(FMT).strip())
                err = msgpack.unpackb(
                    recvall(self.client_peer_socket, res_len), object_hook=RequestException.from_dict, raw=False
                )
                self._report_failure(temp_path, getattr(err, "msg", str(err)))
                return
            if res_type != HeaderCode.FILE_REQUEST.value:
                if not res_type:
                    raise ConnectionError(f"{self.sender} closed the connection without sending the file")
                raise ConnectionError(f"Unexpected response [{res_type}] from {self.sender}")

            sender_sock, _ = file_recv_socket.accept()
            sender_sock.settimeout(self.PEER_TIMEOUT_SECONDS)
            sender_type = recvall(sender_sock, HEADER_TYPE_LEN).decode(FMT)
            if sender_type != HeaderCode.DIRECT_TRANSFER.value:
                raise ConnectionError(f"Unexpected transfer header [{sender_type}] from {self.sender}")

            file_header_len = int(recvall(sender_sock, HEADER_MSG_LEN).decode(FMT))
            file_header: FileMetadata = msgpack.unpackb(recvall(sender_sock, file_header_len))
            expected_size = int(file_header["size"])
            downloads_dir = user_settings.get("downloads_folder_path", str(Path.home() / "Downloads"))
            final_download_path = get_unique_filename(Path(downloads_dir) / file_header["path"])

            temp_path.parent.mkdir(parents=True, exist_ok=True)
            with temp_path.open("ab") as file_to_write:
                byte_count = 0
                h = hashlib.sha1()
                if transfer_progress.get(temp_path) is None:
                    transfer_progress[temp_path] = {}
                transfer_progress[temp_path]["status"] = TransferStatus.DOWNLOADING
                if offset == 0 and self.parent_dir is None:
                    self.signals.receiving_new_file.emit((temp_path, expected_size, True))

                while True:
                    if transfer_progress[temp_path].get("status") == TransferStatus.PAUSED:
                        return
                    file_bytes = sender_sock.recv(FILE_BUFFER_LEN)
                    if not offset and not is_tiny_file:
                        h.update(file_bytes)
                    num_bytes = len(file_bytes)
                    byte_count += num_bytes
                    transfer_progress[temp_path]["progress"] = byte_count + offset
                    file_to_write.write(file_bytes)
                    if self.parent_dir is None:
                        self.signals.file_progress_update.emit(temp_path)
                    else:
                        self.signals.dir_progress_update.emit((self.parent_dir, num_bytes))
                    if num_bytes == 0:
                        break

            # The sender closes the connection when it is done; make sure it was not cut off early.
            # The partial file stays in the temp folder so Retry resumes from where it stopped.
            if byte_count + offset < expected_size:
                raise ConnectionError(
                    f"Transfer interrupted after {byte_count + offset} of {expected_size} bytes"
                )

            final_download_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(temp_path, final_download_path)
            transfer_progress[temp_path]["status"] = TransferStatus.COMPLETED
            self.signals.file_download_complete.emit(temp_path)
            if temp_path in transfer_progress:
                del transfer_progress[temp_path]
        except Exception as e:
            self._report_failure(temp_path, str(e) or e.__class__.__name__)
        finally:
            for sock in (sender_sock, file_recv_socket, self.client_peer_socket):
                if sock is not None:
                    try:
                        sock.close()
                    except Exception:
                        pass


class Ui_PeerFlowMainWindow(QWidget):
    """Modern unified desktop application shell for PeerFlow."""

    PAGE_TITLES = {
        "dashboard": ("Dashboard", "Overview of your network activity and transfers"),
        "search": ("Global Search", "Discover files and shared directories across peer nodes"),
        "transfers": ("Transfers", "Active download streams, uploads, and completed items"),
        "messages": ("Messages", "Direct peer-to-peer real-time conversations"),
        "network": ("Network", "Connected peer nodes and network map"),
        "settings": ("Settings", "Storage paths, server configuration, and client preferences"),
    }

    def __init__(self, MainWindow: QMainWindow):
        global user_settings
        super().__init__()
        self.MainWindow = MainWindow
        self.user_settings: UserSettings = MainWindow.user_settings
        # Share the same dict with the background workers, which read the module-level settings
        # (download folder, share folder). on_settings_saved updates it in place, so changes carry over.
        user_settings = self.user_settings
        self.is_connected = False
        self.heartbeat_thread = None
        self.receive_thread = None

        # Build Shell UI
        self.setupUi(MainWindow)

        # Initialize network backend
        self._init_network(MainWindow)

    def setupUi(self, MainWindow: QMainWindow) -> None:
        """Constructs the modern PeerFlow application shell layout."""
        MainWindow.setObjectName("PeerFlowMainWindow")
        MainWindow.setWindowTitle("PeerFlow")
        MainWindow.resize(1200, 750)
        MainWindow.setMinimumSize(1050, 680)

        # Central layout
        self.centralwidget = QWidget(MainWindow)
        self.centralwidget.setObjectName("centralwidget")
        self.main_hlayout = QHBoxLayout(self.centralwidget)
        self.main_hlayout.setContentsMargins(0, 0, 0, 0)
        self.main_hlayout.setSpacing(0)

        # --- 1. Left Sidebar ---
        self.sidebar = SidebarWidget(self.centralwidget)
        self.sidebar.page_changed.connect(self.on_page_changed)
        uname = self.user_settings.get("uname", "User")
        self.sidebar.set_user_info(uname, "Connecting...", is_online=False)
        self.main_hlayout.addWidget(self.sidebar)

        # --- 2. Right Content Layout (TopBar + ContentStack) ---
        self.right_container = QWidget(self.centralwidget)
        self.right_vlayout = QVBoxLayout(self.right_container)
        self.right_vlayout.setContentsMargins(0, 0, 0, 0)
        self.right_vlayout.setSpacing(0)

        # TopBar
        self.topbar = TopBarWidget(self.right_container)
        self.topbar.settings_clicked.connect(lambda: self.sidebar.navigate_to("settings"))
        self.topbar.set_connection_status(False, "Connecting...", self.user_settings.get("server_ip", ""))
        self.right_vlayout.addWidget(self.topbar)

        # ContentStack (QStackedWidget)
        self.content_stack = QStackedWidget(self.right_container)
        self.content_stack.setObjectName("ContentStack")
        self.content_stack.setStyleSheet("background: transparent;")

        # Instantiate Pages
        self.page_dashboard = DashboardPage()
        self.page_dashboard.navigate_requested.connect(self.sidebar.navigate_to)
        self.page_search = SearchPage()
        self.page_search.search_requested.connect(self.perform_search)
        self.page_search.download_requested.connect(self.start_download_from_search)
        self.page_search.navigate_requested.connect(self.sidebar.navigate_to)
        self.page_transfers = TransfersPage()
        self.page_transfers.pause_requested.connect(self.pause_download)
        self.page_transfers.resume_requested.connect(self.resume_download)
        self.page_transfers.cancel_requested.connect(self.cancel_download)
        self.page_transfers.open_folder_requested.connect(self.open_download_folder)
        self.page_transfers.retry_requested.connect(self.retry_download)
        self.page_messages = MessagesPage()
        self.page_messages.send_requested.connect(self.send_direct_message)
        self.page_network = NetworkPage()
        self.page_network.message_requested.connect(self.start_message_from_network)
        self.page_network.search_requested.connect(self.start_search_from_network)
        self.page_settings = SettingsPage(self.user_settings)
        self.page_settings.settings_saved.connect(self.on_settings_saved)

        self.pages_map = {
            "dashboard": (self.page_dashboard, 0),
            "search": (self.page_search, 1),
            "transfers": (self.page_transfers, 2),
            "messages": (self.page_messages, 3),
            "network": (self.page_network, 4),
            "settings": (self.page_settings, 5),
        }

        self.content_stack.addWidget(self.page_dashboard)
        self.content_stack.addWidget(self.page_search)
        self.content_stack.addWidget(self.page_transfers)
        self.content_stack.addWidget(self.page_messages)
        self.content_stack.addWidget(self.page_network)
        self.content_stack.addWidget(self.page_settings)

        self.right_vlayout.addWidget(self.content_stack)
        self.main_hlayout.addWidget(self.right_container)

        MainWindow.setCentralWidget(self.centralwidget)

        # Initial stats & state
        self.page_dashboard.set_user_info(uname, self.user_settings.get("server_ip", ""), is_connected=False)
        self.page_search.set_connection_state(False, self.user_settings.get("server_ip", ""))
        self.refresh_shared_files_stats()
        self.restore_incomplete_transfers()
        self.page_dashboard.update_transfers_data(transfer_progress, dir_progress)
        self.page_network.update_transfers_data(transfer_progress, dir_progress)

        self.page_dashboard.add_activity_event("server", "PeerFlow application started", f"Ready as {uname}")

        # Set default page
        self.on_page_changed("dashboard")

    def start_message_from_network(self, peer_username: str):
        self.page_messages.peer_list.setCurrentRow(-1)
        for i in range(self.page_messages.peer_list.count()):
            item = self.page_messages.peer_list.item(i)
            if item.data(Qt.UserRole) == peer_username:
                self.page_messages.peer_list.setCurrentItem(item)
                break
        self.sidebar.navigate_to("messages")

    def start_search_from_network(self, peer_username: str):
        """Navigate to search page and pre-fill search with peer username."""
        self.sidebar.navigate_to("search")
        self.page_search.txt_search.setText(f"@{peer_username} ")
        self.page_search.txt_search.setFocus()

    def perform_search(self, query: str):
        """Executes search query asynchronously on thread pool."""
        if not self.is_connected:
            self.page_search.set_connection_state(False)
            return

        worker = SearchWorker(query)
        worker.signals.results_ready.connect(self.page_search.set_search_results)
        worker.signals.error_occurred.connect(self.page_search.set_search_error)
        QThreadPool.globalInstance().start(worker)

    def start_download_from_search(self, item: ItemSearchResult):
        """Starts download for a search result item using existing RequestFileWorker."""
        global selected_uname, selected_file_items
        selected_uname = item.get("owner", "")
        selected_file_items = [item.get("data", {})]
        self.download_files()

        fname = item.get("data", {}).get("name", "file")
        owner = item.get("owner", "peer")
        self.page_dashboard.add_activity_event("transfer", "Download started from search", f"{fname} (from {owner})")
        self.page_dashboard.update_transfers_data(transfer_progress, dir_progress)
        self.page_network.update_transfers_data(transfer_progress, dir_progress)

    def download_files(self):
        """Reused core download initiation logic across all selected file items."""
        global selected_uname, client_send_socket, transfer_progress, selected_file_items, server_socket_mutex, uname_to_ip, dir_progress
        pool = QThreadPool.globalInstance()

        for item in selected_file_items:
            path_key = TEMP_FOLDER_PATH / selected_uname / item.get("path", "")
            # Skip items already in progress, but let a failed download be requested again
            if path_key in transfer_progress and transfer_progress[path_key].get("status") != TransferStatus.FAILED:
                continue

            server_socket_mutex.lock()
            peer_ip = uname_to_ip.get(selected_uname)
            if peer_ip is None:
                try:
                    peer_ip = request_ip(selected_uname, client_send_socket)
                    uname_to_ip[selected_uname] = peer_ip
                except Exception:
                    peer_ip = None
            server_socket_mutex.unlock()

            if not peer_ip:
                logging.error(f"Cannot resolve peer IP for {selected_uname}")
                continue

            transfer_progress[path_key] = {
                "progress": 0,
                "status": TransferStatus.NEVER_STARTED,
            }

            file_size = item.get("size") or 0
            self.page_transfers.add_or_update_transfer(
                path=path_key,
                name=item.get("name") or path_key.name,
                direction="download",
                peer=selected_uname,
                current_bytes=0,
                total_bytes=file_size,
                status=TransferStatus.DOWNLOADING,
            )

            if item.get("type") == "file":
                worker = RequestFileWorker(item, peer_ip, selected_uname, None)
                worker.signals.receiving_new_file.connect(self.on_file_progress_started)
                worker.signals.file_progress_update.connect(self.on_file_progress_updated)
                worker.signals.file_download_complete.connect(self.on_file_download_finished)
                worker.signals.download_failed.connect(self.on_download_failed)
                pool.start(worker)
            else:
                files_to_request = []
                get_files_in_dir(item.get("children", []), files_to_request)
                dir_path = TEMP_FOLDER_PATH / selected_uname / item.get("path", "")
                dir_total_size = get_directory_size(item, 0, 0)[0]
                dir_progress[dir_path] = {
                    "current": 0,
                    "total": dir_total_size,
                    "status": TransferStatus.DOWNLOADING,
                    "mutex": QMutex(),
                }
                self.page_transfers.add_or_update_transfer(
                    path=dir_path,
                    name=dir_path.name,
                    direction="download",
                    peer=selected_uname,
                    current_bytes=0,
                    total_bytes=dir_total_size,
                    status=TransferStatus.DOWNLOADING,
                )
                for f in files_to_request:
                    f_key = TEMP_FOLDER_PATH / selected_uname / f.get("path", "")
                    transfer_progress[f_key] = {
                        "progress": 0,
                        "status": TransferStatus.NEVER_STARTED,
                    }
                    worker = RequestFileWorker(f, peer_ip, selected_uname, dir_path)
                    worker.signals.dir_progress_update.connect(self.on_dir_progress_updated)
                    worker.signals.download_failed.connect(self.on_download_failed)
                    pool.start(worker)

    def on_file_progress_started(self, data: tuple):
        """Called when file download starts."""
        temp_path, file_size, is_file = data
        peer_name = ""
        try:
            rel = temp_path.relative_to(TEMP_FOLDER_PATH)
            peer_name = str(rel.parts[0])
        except Exception:
            pass

        self.page_transfers.add_or_update_transfer(
            path=temp_path,
            name=temp_path.name,
            direction="download",
            peer=peer_name,
            current_bytes=transfer_progress.get(temp_path, {}).get("progress", 0),
            total_bytes=file_size,
            status=TransferStatus.DOWNLOADING,
        )
        self.page_dashboard.update_transfers_data(transfer_progress, dir_progress)
        self.page_network.update_transfers_data(transfer_progress, dir_progress)

    def on_file_progress_updated(self, path: Path):
        """Called on periodic chunk progress update."""
        curr = transfer_progress.get(path, {}).get("progress", 0)
        status = transfer_progress.get(path, {}).get("status", TransferStatus.DOWNLOADING)
        self.page_transfers.add_or_update_transfer(
            path=path,
            current_bytes=curr,
            status=status,
        )
        self.page_dashboard.update_transfers_data(transfer_progress, dir_progress)
        self.page_network.update_transfers_data(transfer_progress, dir_progress)

    def on_file_download_finished(self, path: Path):
        """Called when a file download completes."""
        downloads_dir = self.user_settings.get("downloads_folder_path", str(Path.home() / "Downloads"))
        self.page_transfers.add_or_update_transfer(
            path=path,
            status=TransferStatus.COMPLETED,
            final_path=str(Path(downloads_dir)),
        )
        self.page_dashboard.add_activity_event("transfer", "Download completed", path.name)
        self.page_dashboard.update_transfers_data(transfer_progress, dir_progress)
        self.page_network.update_transfers_data(transfer_progress, dir_progress)

    def on_download_failed(self, data: tuple):
        """Called when a file download fails, so its card shows Failed (with Retry) instead of hanging."""
        temp_path, parent_dir, reason = data
        if parent_dir is None:
            card_path = temp_path
            current = transfer_progress.get(temp_path, {}).get("progress", 0)
        else:
            card_path = parent_dir
            current = 0
            if parent_dir in dir_progress:
                dir_progress[parent_dir]["status"] = TransferStatus.FAILED
                current = dir_progress[parent_dir].get("current", 0)
        self.page_transfers.add_or_update_transfer(
            path=card_path,
            current_bytes=current,
            status=TransferStatus.FAILED,
            error_message=reason,
        )
        self.page_dashboard.add_activity_event("transfer", "Download failed", f"{Path(card_path).name}: {reason}")
        self.page_dashboard.update_transfers_data(transfer_progress, dir_progress)
        self.page_network.update_transfers_data(transfer_progress, dir_progress)

    def on_dir_progress_updated(self, data: tuple):
        """Called on directory chunk progress update."""
        dir_path, num_bytes = data
        if dir_path in dir_progress:
            dir_progress[dir_path]["mutex"].lock()
            dir_progress[dir_path]["current"] += num_bytes
            current = dir_progress[dir_path]["current"]
            total = dir_progress[dir_path]["total"]
            is_complete = current >= total and total > 0
            dir_progress[dir_path]["mutex"].unlock()

            status = TransferStatus.COMPLETED if is_complete else TransferStatus.DOWNLOADING
            downloads_dir = self.user_settings.get("downloads_folder_path", str(Path.home() / "Downloads"))
            self.page_transfers.add_or_update_transfer(
                path=dir_path,
                name=dir_path.name,
                direction="download",
                current_bytes=current,
                total_bytes=total,
                status=status,
                final_path=str(Path(downloads_dir)),
            )
        self.page_dashboard.update_transfers_data(transfer_progress, dir_progress)
        self.page_network.update_transfers_data(transfer_progress, dir_progress)

    def pause_download(self, path: Any):
        """Slot function to pause an active download."""
        global transfer_progress, dir_progress
        if not path:
            return
        path_obj = Path(path)
        logging.debug(f"PeerFlow: Pausing transfer {path_obj}")

        if path_obj.is_file() or path_obj in transfer_progress:
            if path_obj in transfer_progress:
                transfer_progress[path_obj]["status"] = TransferStatus.PAUSED
        else:
            for p, prog in transfer_progress.items():
                if path_obj in p.parents:
                    if prog.get("status") in [TransferStatus.DOWNLOADING, TransferStatus.NEVER_STARTED]:
                        prog["status"] = TransferStatus.PAUSED
            if path_obj in dir_progress:
                dir_progress[path_obj]["status"] = TransferStatus.PAUSED

        self.page_transfers.add_or_update_transfer(
            path=path,
            status=TransferStatus.PAUSED,
        )
        self.page_dashboard.update_transfers_data(transfer_progress, dir_progress)
        self.page_network.update_transfers_data(transfer_progress, dir_progress)
        self.page_dashboard.add_activity_event("transfer", "Download paused", Path(path).name)

    def resume_download(self, path: Any):
        """Slot function to resume a paused download using RequestFileWorker."""
        global transfer_progress, dir_progress, client_send_socket, server_socket_mutex, uname_to_ip
        if not path:
            return
        path_obj = Path(path)
        logging.debug(f"PeerFlow: Resuming transfer {path_obj}")

        # Extract peer username from temp path
        peer_name = ""
        try:
            rel = path_obj.relative_to(TEMP_FOLDER_PATH)
            peer_name = str(rel.parts[0])
        except Exception:
            pass

        if not peer_name:
            item_data = self.page_transfers.transfers_data.get(str(path), {})
            peer_name = item_data.get("peer", "")

        server_socket_mutex.lock()
        peer_ip = uname_to_ip.get(peer_name)
        if peer_ip is None and peer_name:
            try:
                peer_ip = request_ip(peer_name, client_send_socket)
                if peer_ip:
                    uname_to_ip[peer_name] = peer_ip
            except Exception:
                peer_ip = None
        server_socket_mutex.unlock()

        if not peer_ip:
            logging.error(f"Cannot resolve peer IP for {peer_name}")
            return

        pool = QThreadPool.globalInstance()

        if path_obj.is_file() or path_obj in transfer_progress:
            if path_obj in transfer_progress:
                transfer_progress[path_obj]["status"] = TransferStatus.DOWNLOADING

            subpath = path_obj.name
            try:
                subpath = str(path_obj.relative_to(TEMP_FOLDER_PATH / peer_name))
            except Exception:
                pass

            file_item: DirData = {
                "name": path_obj.name,
                "path": subpath,
                "type": "file",
                "size": 0,
                "hash": None,
                "compression": CompressionMethod.NONE,
                "children": None,
            }
            worker = RequestFileWorker(file_item, peer_ip, peer_name, None)
            worker.signals.receiving_new_file.connect(self.on_file_progress_started)
            worker.signals.file_progress_update.connect(self.on_file_progress_updated)
            worker.signals.file_download_complete.connect(self.on_file_download_finished)
            worker.signals.download_failed.connect(self.on_download_failed)
            pool.start(worker)
        elif path_obj.is_dir() or path_obj in dir_progress:
            paused_items: list[DirData] = []
            for (pathname, progress) in transfer_progress.items():
                if path_obj in pathname.parents:
                    if progress.get("status") in (TransferStatus.PAUSED, TransferStatus.FAILED):
                        progress["status"] = TransferStatus.DOWNLOADING
                        try:
                            rel_f = str(pathname.relative_to(TEMP_FOLDER_PATH / peer_name))
                        except Exception:
                            rel_f = pathname.name
                        paused_items.append(
                            {
                                "name": pathname.name,
                                "path": rel_f,
                                "type": "file",
                                "size": 0,
                                "hash": None,
                                "compression": CompressionMethod.NONE,
                                "children": None,
                            }
                        )

            for file in paused_items:
                worker = RequestFileWorker(file, peer_ip, peer_name, path_obj)
                worker.signals.dir_progress_update.connect(self.on_dir_progress_updated)
                worker.signals.download_failed.connect(self.on_download_failed)
                pool.start(worker)

        self.page_transfers.add_or_update_transfer(
            path=path,
            status=TransferStatus.DOWNLOADING,
        )
        self.page_dashboard.update_transfers_data(transfer_progress, dir_progress)
        self.page_network.update_transfers_data(transfer_progress, dir_progress)
        self.page_dashboard.add_activity_event("transfer", "Download resumed", Path(path).name)

    def cancel_download(self, path: Any):
        """Slot function to cancel a download and remove from active list."""
        global transfer_progress, dir_progress
        if not path:
            return
        path_obj = Path(path)
        logging.debug(f"PeerFlow: Cancelling transfer {path_obj}")

        if path_obj in transfer_progress:
            transfer_progress[path_obj]["status"] = TransferStatus.FAILED
        for p, prog in list(transfer_progress.items()):
            if path_obj in p.parents:
                prog["status"] = TransferStatus.FAILED

        self.page_transfers.remove_transfer(path)
        self.page_dashboard.update_transfers_data(transfer_progress, dir_progress)
        self.page_network.update_transfers_data(transfer_progress, dir_progress)
        self.page_dashboard.add_activity_event("transfer", "Download cancelled", Path(path).name)

    def open_download_folder(self, target_folder: str):
        """Opens destination directory in the OS native file explorer."""
        target = target_folder or self.user_settings.get("downloads_folder_path", str(Path.home() / "Downloads"))
        target_path = Path(target)
        if not target_path.exists():
            target_path.mkdir(parents=True, exist_ok=True)

        try:
            if sys.platform == "win32":
                os.startfile(str(target_path))
            elif sys.platform == "darwin":
                import subprocess
                subprocess.Popen(["open", str(target_path)])
            else:
                import subprocess
                subprocess.Popen(["xdg-open", str(target_path)])
        except Exception as e:
            logging.error(f"Error opening downloads directory ({target}): {e}")

    def retry_download(self, path: Any):
        """Retries a failed download."""
        self.resume_download(path)

    def restore_incomplete_transfers(self):
        """Restores incomplete downloads found in TEMP_FOLDER_PATH on app startup."""
        global transfer_progress
        try:
            incomplete = generate_transfer_progress()
            for p, prog in incomplete.items():
                transfer_progress[p] = prog
                sender = ""
                try:
                    rel = p.relative_to(TEMP_FOLDER_PATH)
                    sender = str(rel.parts[0])
                except Exception:
                    pass
                self.page_transfers.add_or_update_transfer(
                    path=p,
                    name=p.name,
                    direction="download",
                    peer=sender,
                    current_bytes=prog.get("progress", 0),
                    total_bytes=prog.get("progress", 0),
                    status=TransferStatus.PAUSED,
                )
            if incomplete:
                self.page_dashboard.update_transfers_data(transfer_progress, dir_progress)
                self.page_network.update_transfers_data(transfer_progress, dir_progress)
        except Exception as e:
            logging.debug(f"Restore incomplete transfers: {e}")

    def on_page_changed(self, page_id: str):
        """Switches the active content stack page and updates TopBar title."""
        if page_id in self.pages_map:
            page_widget, index = self.pages_map[page_id]
            self.content_stack.setCurrentIndex(index)
            title, subtitle = self.PAGE_TITLES.get(page_id, (page_id.title(), ""))
            self.topbar.set_title(title, subtitle)
            if page_id == "dashboard":
                self.refresh_shared_files_stats()
                self.page_dashboard.update_transfers_data(transfer_progress, dir_progress)
                self.page_network.update_transfers_data(transfer_progress, dir_progress)

    def on_settings_saved(self, new_settings: dict):
        """Handles settings update from the SettingsPage."""
        self.user_settings.update(new_settings)
        uname = self.user_settings.get("uname", "User")
        server_ip = self.user_settings.get("server_ip", "")
        self.sidebar.set_user_info(uname, "Online" if self.is_connected else "Offline", is_online=self.is_connected)
        self.topbar.set_connection_status(self.is_connected, "Connected" if self.is_connected else "Offline", server_ip)
        self.page_dashboard.set_user_info(uname, server_ip, self.is_connected)
        self.refresh_shared_files_stats()
        self.page_dashboard.add_activity_event("server", "Preferences updated", "Local configuration saved")

    def refresh_shared_files_stats(self):
        """Calculates real shared files count and total size from configured share folder."""
        share_path = self.user_settings.get("share_folder_path", "")
        count = 0
        total_size = 0
        if share_path and Path(share_path).exists():
            try:
                for root, _, files in os.walk(share_path):
                    for f in files:
                        fp = Path(root) / f
                        try:
                            total_size += fp.stat().st_size
                            count += 1
                        except Exception:
                            pass
            except Exception as e:
                logging.debug(f"Error reading share folder stats: {e}")
        self.page_dashboard.update_shared_files_data(count, total_size, share_path)
        self.page_network.update_shared_files_data(count, total_size, share_path)

    def on_message_received(self, msg: dict):
        """Handles incoming direct messages and logs real event."""
        sender = msg.get("sender", "Peer")
        content = msg.get("content", "")
        preview = (content[:35] + "...") if len(content) > 35 else content
        self.page_dashboard.add_activity_event("message", f"Message from {sender}", preview)
        self.page_messages.add_message(sender, sender, content)

    def send_direct_message(self, peer_username: str, content: str):
        """Sends a message to the target peer via direct socket."""
        global client_send_socket, uname_to_ip, server_socket_mutex, self_uname
        
        server_socket_mutex.lock()
        peer_ip = ""
        try:
            if uname_to_ip.get(peer_username) is None:
                peer_ip = request_ip(peer_username, client_send_socket)
                if peer_ip:
                    uname_to_ip[peer_username] = peer_ip
            else:
                peer_ip = uname_to_ip[peer_username]
        except Exception as e:
            logging.error(f"Error fetching ip for {peer_username}: {e}")
        finally:
            server_socket_mutex.unlock()
            
        if not peer_ip:
            logging.error(f"Could not find IP for {peer_username}")
            return
            
        try:
            # FMT, HeaderCode, HEADER_MSG_LEN and CLIENT_RECV_PORT come from the module-level imports
            # (utils.constants / utils.types); importing them from utils.socket_functions raised ImportError.
            msg_bytes = content.encode(FMT)
            header = f"{HeaderCode.MESSAGE.value}{len(msg_bytes):<{HEADER_MSG_LEN}}".encode(FMT)
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client_peer_socket:
                client_peer_socket.connect((peer_ip, CLIENT_RECV_PORT))
                client_peer_socket.sendall(header + msg_bytes)

            # Locally store and render the outgoing message
            self.page_messages.add_message(peer_username, self_uname, content)
        except Exception as e:
            logging.error(f"Failed to send message to {peer_username}: {e}")

    def on_file_incoming(self, data: tuple):
        """Handles incoming file transfer notification and updates dashboard."""
        try:
            metadata, sender, _ = data
            fname = metadata.get("path", "file") if isinstance(metadata, dict) else "file"
            self.page_dashboard.add_activity_event("transfer", f"Incoming file from {sender}", fname)
            self.page_dashboard.update_transfers_data(transfer_progress, dir_progress)
            self.page_network.update_transfers_data(transfer_progress, dir_progress)
        except Exception as e:
            logging.debug(f"Error in on_file_incoming: {e}")

    def _init_network(self, MainWindow: QMainWindow):
        """Connects to server, registers username, and launches background workers."""
        global client_send_socket, client_recv_socket, self_uname

        self_uname = self.user_settings.get("uname", "")
        server_ip = self.user_settings.get("server_ip", "")

        try:
            # Bind client receive socket
            try:
                client_recv_socket.bind(("", CLIENT_RECV_PORT))
            except Exception as e:
                logging.debug(f"Client recv socket already bound or re-binding: {e}")

            # Connect to server
            if server_ip:
                server_addr = (server_ip, SERVER_RECV_PORT)
                client_send_socket.settimeout(5)
                client_send_socket.connect(server_addr)
                client_send_socket.settimeout(None)

                # Register username
                username_bytes = self_uname.encode(FMT)
                header = f"{HeaderCode.NEW_CONNECTION.value}{len(username_bytes):<{HEADER_MSG_LEN}}".encode(FMT)
                client_send_socket.send(header + username_bytes)
                resp_type = client_send_socket.recv(HEADER_TYPE_LEN).decode(FMT)

                if resp_type == HeaderCode.NEW_CONNECTION.value:
                    self.is_connected = True
                    logging.info(f"Registered on PeerFlow server as {self_uname}")
                    self.page_dashboard.set_connection_state(True, server_ip)
                    self.page_search.set_connection_state(True, server_ip)
                    self.page_network.set_connection_state(True, server_ip)
                    self.page_dashboard.add_activity_event("server", "Connected to server", f"Heartbeat verified at {server_ip}")

                    # Send share manifest
                    share_path = self.user_settings.get("share_folder_path")
                    if share_path and Path(share_path).exists():
                        update_share_data(Path(share_path), client_send_socket)
                else:
                    error_len = int(client_send_socket.recv(HEADER_MSG_LEN).decode(FMT).strip())
                    error_data = client_send_socket.recv(error_len)
                    exception = msgpack.unpackb(error_data, object_hook=RequestException.from_dict, raw=False)
                    logging.warning(f"Server returned registration error: {exception.msg}")
                    raise Exception(exception.msg)

                # Start Heartbeat Thread
                self.heartbeat_thread = QThread()
                self.heartbeat_worker = HeartbeatWorker()
                self.heartbeat_worker.moveToThread(self.heartbeat_thread)
                self.heartbeat_thread.started.connect(self.heartbeat_worker.run)
                self.heartbeat_worker.update_status.connect(self.update_online_status)
                self.heartbeat_worker.connection_lost.connect(self.on_connection_lost)
                self.heartbeat_thread.start(QThread.LowestPriority)

            # Start Receive Thread
            self.receive_thread = QThread()
            self.receive_worker = ReceiveHandler()
            self.receive_worker.moveToThread(self.receive_thread)
            self.receive_thread.started.connect(self.receive_worker.run)
            self.receive_worker.message_received.connect(self.on_message_received)
            self.receive_worker.file_incoming.connect(self.on_file_incoming)
            self.receive_thread.start(QThread.HighestPriority)

            # Update UI indicators
            self.sidebar.set_user_info(self_uname, "Online" if self.is_connected else "Offline", is_online=self.is_connected)
            self.topbar.set_connection_status(self.is_connected, "Connected" if self.is_connected else "Offline", server_ip)
            self.page_search.set_connection_state(self.is_connected, server_ip)
            self.page_network.set_connection_state(self.is_connected, server_ip)

        except Exception as e:
            logging.error(f"Could not connect to PeerFlow server ({server_ip}): {e}")
            self.is_connected = False
            self.sidebar.set_user_info(self_uname, "Offline", is_online=False)
            self.topbar.set_connection_status(False, "Offline", server_ip)
            self.page_dashboard.set_connection_state(False, server_ip, "Offline")
            self.page_dashboard.add_activity_event("server", "Connection failed", str(e))
            
            # Close and re-create socket so that future connection attempts in StartupWindow can work
            try:
                client_send_socket.close()
            except:
                pass
            client_send_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.page_search.set_connection_state(False, server_ip)
            self.page_network.set_connection_state(False, server_ip, "Offline")
            self.page_dashboard.add_activity_event("server", "Offline mode", "Could not reach server")

    def update_online_status(self, new_status: dict[str, float]):
        """Callback from HeartbeatWorker with latest peer statuses."""
        global uname_to_status
        old_users = set(uname_to_status.keys())
        new_users = set(new_status.keys())
        for u in new_users.difference(old_users):
            if u != self_uname:
                self.page_dashboard.add_activity_event("peer", f"Peer '{u}' online", "Discovered via heartbeat")
        for u in old_users.difference(new_users):
            if u != self_uname:
                self.page_dashboard.add_activity_event("peer", f"Peer '{u}' offline", "Heartbeat lost")

        uname_to_status = new_status
        self.page_dashboard.update_peers_data(new_status)
        self.page_network.update_peers(new_status, uname_to_ip)
        
        # update MessagesPage peer list
        peers = {uname: True for uname in new_status.keys() if uname != self_uname}
        # Add offline peers that are in our uname_to_ip cache but not online
        for uname in list(uname_to_ip.keys()) + list(self.page_messages.messages_store.keys()):
            if uname != self_uname and uname not in peers:
                peers[uname] = False
        self.page_messages.update_peers(peers)

    def on_connection_lost(self, err_msg: str):
        """Callback when connection to server is interrupted."""
        self.is_connected = False
        uname = self.user_settings.get("uname", "User")
        server_ip = self.user_settings.get("server_ip", "")
        self.sidebar.set_user_info(uname, "Offline", is_online=False)
        self.topbar.set_connection_status(False, "Offline", server_ip)
        self.page_dashboard.set_connection_state(False, server_ip, "Offline")
        self.page_search.set_connection_state(False, server_ip)
        self.page_network.set_connection_state(False, server_ip, "Offline")
        self.page_dashboard.add_activity_event("server", "Connection lost", err_msg)

    def dump_progress_data(self):
        """Preserved data persistence callback on application exit."""
        logging.debug("PeerFlow: dumping progress data on close.")
        try:
            with (Path.home() / ".Drizzle/db/transfer_progress.pkl").open(mode="wb") as f:
                pickle.dump(transfer_progress, f)
        except Exception as e:
            logging.debug(f"Dump transfer progress: {e}")

    def closeEvent(self, event):
        """Closes background threads gracefully on window exit."""
        if self.heartbeat_thread and self.heartbeat_thread.isRunning():
            self.heartbeat_thread.quit()
        if self.receive_thread and self.receive_thread.isRunning():
            self.receive_thread.quit()
        return super().closeEvent(event)
