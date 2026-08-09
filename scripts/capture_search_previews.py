"""Script to capture visual artifact previews of PeerFlow Modern Search Experience."""

import os
import sys
from pathlib import Path

# Paths
root_dir = Path(__file__).resolve().parent.parent
src_dir = root_dir / "src"
client_dir = src_dir / "client"
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))
if str(client_dir) not in sys.path:
    sys.path.insert(0, str(client_dir))

# Headless / standard preview generation
# os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PyQt5.QtCore import QSize, Qt
from PyQt5.QtGui import QColor, QPainter, QPixmap
from PyQt5.QtWidgets import QApplication, QMainWindow

app = QApplication.instance()
if app is None:
    app = QApplication(sys.argv)

from ui.pages.search_page import SearchPage
from ui.PeerFlowMainWindow import Ui_PeerFlowMainWindow
from ui.theme import get_app_stylesheet

artifact_dir = Path(r"C:\Users\lenovo\.gemini\antigravity-ide\brain\5bd7ae9d-70ec-45c7-9c8c-722033ac1188")
artifact_dir.mkdir(parents=True, exist_ok=True)

# Sample rich dataset representing multiple peers and file types
sample_results = [
    {
        "owner": "rahul_dev",
        "data": {
            "name": "Operating_Systems_Three_Easy_Pieces.pdf",
            "path": "cs/textbooks/Operating_Systems_Three_Easy_Pieces.pdf",
            "type": "file",
            "size": 24891230,
            "hash": "a1b2c3d4e5",
            "compression": 0,
            "children": None,
        },
    },
    {
        "owner": "priya_sharma",
        "data": {
            "name": "Operating_Systems_Three_Easy_Pieces.pdf",
            "path": "Operating_Systems_Three_Easy_Pieces.pdf",
            "type": "file",
            "size": 24891230,
            "hash": "a1b2c3d4e5",
            "compression": 0,
            "children": None,
        },
    },
    {
        "owner": "alex_morgan",
        "data": {
            "name": "distributed_systems_lecture_04.mp4",
            "path": "lectures/distributed_systems_lecture_04.mp4",
            "type": "file",
            "size": 412854930,
            "hash": "b2c3d4e5f6",
            "compression": 0,
            "children": None,
        },
    },
    {
        "owner": "marcus_k",
        "data": {
            "name": "imagenet_subset_val.tar.gz",
            "path": "datasets/imagenet_subset_val.tar.gz",
            "type": "file",
            "size": 189234850,
            "hash": "c3d4e5f6g7",
            "compression": 0,
            "children": None,
        },
    },
    {
        "owner": "sarah_chen",
        "data": {
            "name": "p2p_mesh_network_code",
            "path": "projects/p2p_mesh_network_code",
            "type": "directory",
            "size": None,
            "hash": None,
            "compression": 0,
            "children": [
                {
                    "name": "node.py",
                    "path": "projects/p2p_mesh_network_code/node.py",
                    "type": "file",
                    "size": 14200,
                    "hash": "d4e5f6g7h8",
                    "compression": 0,
                    "children": None,
                },
                {
                    "name": "protocol.py",
                    "path": "projects/p2p_mesh_network_code/protocol.py",
                    "type": "file",
                    "size": 28400,
                    "hash": "e5f6g7h8i9",
                    "compression": 0,
                    "children": None,
                },
            ],
        },
    },
    {
        "owner": "alex_morgan",
        "data": {
            "name": "network_topology_diagram.png",
            "path": "docs/network_topology_diagram.png",
            "type": "file",
            "size": 3489201,
            "hash": "f6g7h8i9j0",
            "compression": 0,
            "children": None,
        },
    },
]


def capture_window(win, filepath: Path):
    win.resize(1200, 750)
    win.show()
    app.processEvents()
    pix = win.grab()
    pix.save(str(filepath), "PNG")
    print(f"Captured: {filepath.name}")


def main():
    app.setStyleSheet(get_app_stylesheet())

    # --- 1. Shell with Search Populated Results State ---
    win = QMainWindow()
    win.user_settings = {
        "uname": "Alex",
        "server_ip": "",
        "share_folder_path": str(root_dir / "src"),
        "downloads_folder_path": str(Path.home() / "Downloads"),
    }
    ui = Ui_PeerFlowMainWindow(win)
    ui.is_connected = True
    ui.sidebar.set_user_info("Alex", "Online", is_online=True)
    ui.topbar.set_connection_status(True, "Connected", "192.168.1.50")
    ui.sidebar.navigate_to("search")
    ui.page_search.set_connection_state(True, "192.168.1.50")
    ui.page_search.txt_search.setText("systems")
    ui.page_search.current_query = "systems"
    ui.page_search.set_search_results(sample_results)

    # Click first download to show active feedback & toast
    first_card = None
    for i in range(ui.page_search.results_layout.count()):
        w = ui.page_search.results_layout.itemAt(i).widget()
        if w and hasattr(w, "btn_download"):
            first_card = w
            break
    if first_card:
        first_card.btn_download.click()

    capture_window(win, artifact_dir / "search_results_state.png")

    # --- 2. Shell with Search Initial State ---
    win_init = QMainWindow()
    win_init.user_settings = win.user_settings
    ui_init = Ui_PeerFlowMainWindow(win_init)
    ui_init.is_connected = True
    ui_init.sidebar.set_user_info("Alex", "Online", is_online=True)
    ui_init.topbar.set_connection_status(True, "Connected", "192.168.1.50")
    ui_init.sidebar.navigate_to("search")
    ui_init.page_search.set_connection_state(True, "192.168.1.50")
    capture_window(win_init, artifact_dir / "search_initial_state.png")

    # --- 3. Shell with Search Empty State ---
    win_empty = QMainWindow()
    win_empty.user_settings = win.user_settings
    ui_empty = Ui_PeerFlowMainWindow(win_empty)
    ui_empty.is_connected = True
    ui_empty.sidebar.set_user_info("Alex", "Online", is_online=True)
    ui_empty.topbar.set_connection_status(True, "Connected", "192.168.1.50")
    ui_empty.sidebar.navigate_to("search")
    ui_empty.page_search.set_connection_state(True, "192.168.1.50")
    ui_empty.page_search.txt_search.setText("quantum_cryptography")
    ui_empty.page_search.current_query = "quantum_cryptography"
    ui_empty.page_search.set_search_results([])
    capture_window(win_empty, artifact_dir / "search_empty_state.png")

    # --- 4. Shell with Search Offline State ---
    win_off = QMainWindow()
    win_off.user_settings = win.user_settings
    ui_off = Ui_PeerFlowMainWindow(win_off)
    ui_off.is_connected = False
    ui_off.sidebar.set_user_info("Alex", "Offline", is_online=False)
    ui_off.topbar.set_connection_status(False, "Offline", "192.168.1.50")
    ui_off.sidebar.navigate_to("search")
    ui_off.page_search.set_connection_state(False, "192.168.1.50")
    capture_window(win_off, artifact_dir / "search_offline_state.png")

    print("All search previews captured successfully!")


if __name__ == "__main__":
    main()
