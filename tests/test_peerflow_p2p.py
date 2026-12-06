"""Regression tests for the peer-to-peer data plane: serving files, downloading them, and direct messages.

These use real loopback sockets rather than mocks, because the earlier suite mocked the network and so
missed that peers could not serve files and that sending a chat message raised ImportError.
"""

import hashlib
import os
import socket
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

root_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root_dir / "src"))
sys.path.insert(0, str(root_dir / "src" / "client"))

import msgpack
from PyQt5.QtCore import QThreadPool
from PyQt5.QtWidgets import QApplication

import ui.PeerFlowMainWindow as pfmw
from utils.constants import FMT, HEADER_MSG_LEN, HEADER_TYPE_LEN
from utils.exceptions import ExceptionCode, RequestException
from utils.socket_functions import recvall
from utils.types import HeaderCode, TransferStatus


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class FakeSharingPeer:
    """Accepts one connection on a port and hands its file request to ReceiveHandler.handle_file_request,
    the same way the real receive loop does."""

    def __init__(self, port: int, respond=None):
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.listener.bind(("127.0.0.1", port))
        self.listener.listen()
        self.handler = pfmw.ReceiveHandler()
        self.respond = respond
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()

    def _serve(self):
        conn, addr = self.listener.accept()
        with conn:
            header_type = recvall(conn, HEADER_TYPE_LEN).decode(FMT)
            assert header_type == HeaderCode.FILE_REQUEST.value, header_type
            length = int(recvall(conn, HEADER_MSG_LEN).decode(FMT))
            request = msgpack.unpackb(recvall(conn, length))
            if self.respond:
                self.respond(conn, addr[0], request)
            else:
                self.handler.handle_file_request(conn, addr[0], request)
            # Keep the control connection open until the downloader closes it
            conn.settimeout(10)
            try:
                while conn.recv(1024):
                    pass
            except OSError:
                pass
        self.listener.close()


class TestPeerFlowP2P(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.share = base / "share"
        self.downloads = base / "downloads"
        self.temp_folder = base / "tmp"
        for d in (self.share, self.downloads, self.temp_folder):
            d.mkdir()
        (self.share / "Signals").mkdir()
        self.payload = os.urandom(300_000)
        (self.share / "Signals" / "lab_notes.pdf").write_bytes(self.payload)
        (base / "secret.txt").write_text("outside the share folder")

        self.settings = {
            "uname": "tester",
            "share_folder_path": str(self.share),
            "downloads_folder_path": str(self.downloads),
        }
        self.port = _free_port()
        self.patches = [
            patch.object(pfmw, "user_settings", self.settings),
            patch.object(pfmw, "CLIENT_RECV_PORT", self.port),
            patch.object(pfmw, "TEMP_FOLDER_PATH", self.temp_folder),
            patch.object(pfmw, "transfer_progress", {}),
            # Stand-in for the server connection (hash updates go here after a file is sent)
            patch.object(pfmw, "client_send_socket", MagicMock()),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        QThreadPool.globalInstance().waitForDone(5000)
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def _download(self, path: str, size: int):
        item = {"name": Path(path).name, "path": path, "type": "file", "size": size, "hash": None, "children": None}
        worker = pfmw.RequestFileWorker(item, "127.0.0.1", "lab-pc", None)
        completed, failed = [], []
        worker.signals.file_download_complete.connect(completed.append)
        worker.signals.download_failed.connect(failed.append)
        worker.run()
        return completed, failed

    # --- path safety ---

    def test_resolve_shared_path_stays_inside_share_folder(self):
        """Nested files resolve; '../' and absolute paths are rejected."""
        resolved = pfmw.resolve_shared_path(self.share, "Signals/lab_notes.pdf")
        self.assertEqual(resolved, (self.share / "Signals" / "lab_notes.pdf").resolve())
        for bad in ("../secret.txt", "Signals/../../secret.txt", str(Path(self.tmp.name) / "secret.txt")):
            with self.assertRaises(RequestException) as ctx:
                pfmw.resolve_shared_path(self.share, bad)
            self.assertEqual(ctx.exception.code, ExceptionCode.BAD_REQUEST)

    # --- serving + downloading ---

    def test_download_from_peer_end_to_end(self):
        """A peer serves a shared file and the downloader saves an identical copy."""
        FakeSharingPeer(self.port)
        completed, failed = self._download("Signals/lab_notes.pdf", len(self.payload))

        self.assertEqual(failed, [])
        self.assertEqual(len(completed), 1)
        saved = self.downloads / "Signals" / "lab_notes.pdf"
        self.assertTrue(saved.exists())
        self.assertEqual(hashlib.sha256(saved.read_bytes()).digest(), hashlib.sha256(self.payload).digest())

    def test_resume_from_partial_download(self):
        """With part of the file already in the temp folder, only the rest is requested and the result is whole."""
        partial = self.temp_folder / "lab-pc" / "Signals" / "lab_notes.pdf"
        partial.parent.mkdir(parents=True)
        partial.write_bytes(self.payload[:100_000])

        FakeSharingPeer(self.port)
        completed, failed = self._download("Signals/lab_notes.pdf", len(self.payload))

        self.assertEqual(failed, [])
        self.assertEqual((self.downloads / "Signals" / "lab_notes.pdf").read_bytes(), self.payload)

    def test_path_traversal_request_is_refused(self):
        """Requesting a file outside the share folder gets an error reply and nothing is downloaded."""
        FakeSharingPeer(self.port)
        completed, failed = self._download("../secret.txt", 24)

        self.assertEqual(completed, [])
        self.assertEqual(len(failed), 1)
        self.assertIn("outside the share folder", failed[0][2])
        self.assertFalse((self.downloads / "secret.txt").exists())

    def test_missing_file_reports_failure(self):
        """A file that no longer exists on the peer marks the download as FAILED with the peer's reason."""
        with patch.object(pfmw, "update_share_data") as refresh:
            FakeSharingPeer(self.port)
            completed, failed = self._download("gone.pdf", 50_000)

        refresh.assert_called_once()
        self.assertEqual(completed, [])
        temp_path, parent_dir, reason = failed[0]
        self.assertIsNone(parent_dir)
        self.assertIn("not available", reason)
        self.assertEqual(pfmw.transfer_progress[temp_path]["status"], TransferStatus.FAILED)

    def test_interrupted_transfer_is_not_marked_complete(self):
        """If the sender stops early, the partial file stays in temp (for Retry) and the UI is told it failed."""

        def send_half(conn, ip, request):
            conn.sendall(HeaderCode.FILE_REQUEST.value.encode(FMT))
            with socket.create_connection((ip, request["port"])) as data:
                meta = msgpack.packb({"path": request["filepath"], "size": len(self.payload), "hash": None})
                data.sendall(f"{HeaderCode.DIRECT_TRANSFER.value}{len(meta):<{HEADER_MSG_LEN}}".encode(FMT) + meta)
                data.sendall(self.payload[:1000])

        FakeSharingPeer(self.port, respond=send_half)
        completed, failed = self._download("Signals/lab_notes.pdf", len(self.payload))

        self.assertEqual(completed, [])
        self.assertIn("interrupted", failed[0][2])
        self.assertFalse((self.downloads / "Signals" / "lab_notes.pdf").exists())
        self.assertEqual((self.temp_folder / "lab-pc" / "Signals" / "lab_notes.pdf").stat().st_size, 1000)

    def test_unreachable_peer_reports_failure(self):
        """Nothing listening on the peer's port: the failure reaches the UI instead of being only logged."""
        completed, failed = self._download("Signals/lab_notes.pdf", len(self.payload))
        self.assertEqual(completed, [])
        self.assertEqual(len(failed), 1)

    def test_failed_download_updates_transfer_card(self):
        """on_download_failed moves the card to FAILED with the reason shown."""
        fake_self = MagicMock()
        temp_path = self.temp_folder / "lab-pc" / "x.pdf"
        pfmw.Ui_PeerFlowMainWindow.on_download_failed(fake_self, (temp_path, None, "Peer went offline"))
        kwargs = fake_self.page_transfers.add_or_update_transfer.call_args.kwargs
        self.assertEqual(kwargs["status"], TransferStatus.FAILED)
        self.assertEqual(kwargs["error_message"], "Peer went offline")

    # --- direct messages ---

    def test_send_direct_message_reaches_peer(self):
        """send_direct_message no longer raises ImportError, and the peer receives a well-formed MESSAGE packet."""
        received = {}
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.bind(("127.0.0.1", self.port))
        listener.listen()

        def accept():
            conn, _ = listener.accept()
            with conn:
                received["type"] = recvall(conn, HEADER_TYPE_LEN).decode(FMT)
                length = int(recvall(conn, HEADER_MSG_LEN).decode(FMT))
                received["content"] = recvall(conn, length).decode(FMT)

        t = threading.Thread(target=accept, daemon=True)
        t.start()

        fake_self = MagicMock()
        with patch.object(pfmw, "uname_to_ip", {"lab-pc": "127.0.0.1"}), patch.object(pfmw, "self_uname", "tester"):
            pfmw.Ui_PeerFlowMainWindow.send_direct_message(fake_self, "lab-pc", "Hey, नमस्ते!")
        t.join(5)
        listener.close()

        self.assertEqual(received.get("type"), HeaderCode.MESSAGE.value)
        self.assertEqual(received.get("content"), "Hey, नमस्ते!")
        fake_self.page_messages.add_message.assert_called_once_with("lab-pc", "tester", "Hey, नमस्ते!")


if __name__ == "__main__":
    unittest.main()
