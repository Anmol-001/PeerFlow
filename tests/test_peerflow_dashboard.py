"""Automated Verification Suite for PeerFlow Real Dashboard (Sprint 2)."""

import os
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

# Add src and client to sys.path
root_dir = Path(__file__).resolve().parent.parent
if str(root_dir / "src") not in sys.path:
    sys.path.insert(0, str(root_dir / "src"))
if str(root_dir / "src" / "client") not in sys.path:
    sys.path.insert(0, str(root_dir / "src" / "client"))

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication, QMainWindow, QLabel, QPushButton
from ui.pages.dashboard_page import (
    DashboardPage,
    StatCard,
    ActiveTransferItem,
    OnlinePeerItem,
    ActivityLogItem,
    format_bytes,
    format_event_time,
)
from ui.PeerFlowMainWindow import Ui_PeerFlowMainWindow
from utils.constants import ONLINE_TIMEOUT
from utils.types import TransferStatus


class TestPeerFlowDashboard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls.app.setQuitOnLastWindowClosed(False)

    @classmethod
    def tearDownClass(cls):
        import gc
        from PyQt5.QtCore import QThread
        
        cls.leaked_threads = getattr(cls, "leaked_threads", [])
        for obj in gc.get_objects():
            if isinstance(obj, QThread) and obj.isRunning():
                cls.leaked_threads.append(obj)
                
        gc.collect()

    def test_byte_formatter(self):
        self.assertEqual(format_bytes(0), "0 B")
        self.assertEqual(format_bytes(100), "100 B")
        self.assertEqual(format_bytes(1024), "1.0 KB")
        self.assertEqual(format_bytes(1024 * 1024 * 5.5), "5.5 MB")
        self.assertEqual(format_bytes(1024 * 1024 * 1024 * 2.3), "2.3 GB")
        self.assertEqual(format_bytes(None), "—")

    def test_dashboard_welcome_and_connection(self):
        page = DashboardPage()
        
        # Check default state
        self.assertIn("User", page.lbl_welcome.text())
        self.assertIn("Offline", page.pill_connection.text())
        
        # Update user identity & connection
        page.set_user_info("Rahul", "192.168.1.50", is_connected=True)
        self.assertIn("Rahul", page.lbl_welcome.text())
        self.assertIn("Connected", page.pill_connection.text())
        self.assertIn("192.168.1.50", page.pill_connection.text())
        
        # Set offline
        page.set_connection_state(False, "192.168.1.50", "Offline")
        self.assertIn("Offline", page.pill_connection.text())

    def test_dashboard_kpis_and_peers(self):
        page = DashboardPage()
        page.username = "LocalHostUser"
        
        # Test peer status updates
        now = time.time()
        mock_status = {
            "LocalHostUser": now,
            "Alice": now - 2,           # Online
            "Bob": now - 5,             # Online
            "Charlie": now - 25,        # Offline (> 10s timeout)
        }
        page.update_peers_data(mock_status)
        
        # 2 online peers (Alice and Bob; excluding LocalHostUser)
        self.assertIn("2 Online", page.card_peers.lbl_val.text())
        self.assertEqual(page.peers_list_layout.count(), 2)
        
        # Test all peers offline
        page.update_peers_data({"LocalHostUser": now, "Charlie": now - 50})
        self.assertIn("0 Online", page.card_peers.lbl_val.text())
        self.assertIn("No peers currently online", page.peers_list_layout.itemAt(0).widget().text())

    def test_dashboard_shared_files(self):
        page = DashboardPage()
        page.update_shared_files_data(12, 1024 * 1024 * 45, "C:/Users/Shared")
        self.assertIn("12 Files", page.card_shared.lbl_val.text())
        self.assertIn("45.0 MB", page.card_shared.lbl_val.text())
        self.assertIn("Shared", page.card_shared.lbl_sub.text())

    def test_dashboard_transfers(self):
        page = DashboardPage()
        
        # Empty state initially
        self.assertEqual(page.card_transfers.lbl_val.text(), "0 Active")
        self.assertIn("Nothing is transferring", page.transfers_list_layout.itemAt(0).widget().text())
        
        # Add active transfers
        mock_transfers = {
            Path("video_lecture.mp4"): {
                "progress": 500 * 1024 * 1024,
                "total": 1000 * 1024 * 1024,
                "status": TransferStatus.DOWNLOADING,
            },
            Path("notes.pdf"): {
                "progress": 2 * 1024 * 1024,
                "total": 10 * 1024 * 1024,
                "status": TransferStatus.PAUSED,
            },
            Path("finished.zip"): {
                "progress": 50 * 1024 * 1024,
                "total": 50 * 1024 * 1024,
                "status": TransferStatus.COMPLETED,
            },
        }
        page.update_transfers_data(mock_transfers)
        
        # 2 active/paused transfers in stream list
        self.assertIn("2 Active", page.card_transfers.lbl_val.text())
        self.assertIn("Active", page.card_activity.lbl_val.text())
        self.assertEqual(page.transfers_list_layout.count(), 2)

    def test_dashboard_activity_log(self):
        page = DashboardPage()
        
        page.add_activity_event("peer", "Peer 'Alice' online", "Discovered via heartbeat")
        page.add_activity_event("message", "Message from Bob", "Hey, ready to receive?")
        page.add_activity_event("transfer", "Download started", "document.docx")
        
        self.assertEqual(page.activity_list_layout.count(), 3)

    def test_dashboard_navigation_signals(self):
        page = DashboardPage()
        
        nav_targets = []
        page.navigate_requested.connect(lambda target: nav_targets.append(target))
        
        # Find all buttons with navigate_requested triggers
        buttons = page.findChildren(QPushButton)
        for btn in buttons:
            btn.click()
        
        self.assertIn("search", nav_targets)
        self.assertIn("transfers", nav_targets)
        self.assertIn("messages", nav_targets)
        self.assertIn("network", nav_targets)

    @patch("ui.PeerFlowMainWindow.Ui_PeerFlowMainWindow._init_network")
    def test_peerflow_main_window_dashboard_integration(self, mock_init_network):
        win = QMainWindow()
        win.user_settings = {
            "uname": "Tester",
            "server_ip": "127.0.0.1",
            "share_folder_path": str(root_dir / "src"),
            "downloads_folder_path": str(root_dir / "src"),
        }
        
        ui = Ui_PeerFlowMainWindow(win)
        
        # Verify dashboard is default and populated
        self.assertEqual(ui.content_stack.currentIndex(), 0)
        self.assertIn("Tester", ui.page_dashboard.lbl_welcome.text())
        self.assertNotEqual(ui.page_dashboard.card_shared.lbl_val.text(), "0 Files (0 B)")
        
        # Test heartbeat status update propagation
        now = time.time()
        ui.update_online_status({"Tester": now, "PeerAlpha": now, "PeerBeta": now - 30})
        self.assertIn("1 Online", ui.page_dashboard.card_peers.lbl_val.text())
        
        win.deleteLater()
        QApplication.processEvents()


if __name__ == "__main__":
    unittest.main()
