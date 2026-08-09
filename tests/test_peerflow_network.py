"""Automated Verification Suite for PeerFlow Network / Peers Center (Sprint 6)."""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

# Ensure paths
root_dir = Path(__file__).resolve().parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))
src_dir = root_dir / "src"
client_dir = src_dir / "client"
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))
if str(client_dir) not in sys.path:
    sys.path.insert(0, str(client_dir))

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt

from client.ui.pages.network_page import NetworkPage, PeerCard

# Initialize QApplication for tests
app = QApplication.instance()
if not app:
    app = QApplication(sys.argv)


class TestPeerFlowNetworkPage(unittest.TestCase):
    def setUp(self):
        self.page = NetworkPage()

    def test_network_page_initialization(self):
        """Verify the page initializes components properly."""
        self.assertIsNotNone(self.page.kpi_peers)
        self.assertIsNotNone(self.page.kpi_shared)
        self.assertIsNotNone(self.page.kpi_transfers)
        self.assertIsNotNone(self.page.search_input)
        
        self.assertEqual(self.page.conn_status_lbl.text(), "🔴 Offline")
        self.assertTrue(not self.page.empty_offline.isHidden())

    def test_connection_state_rendering(self):
        """Verify updating connection state updates top header and empty states."""
        self.page.set_connection_state(True, "192.168.1.100")
        
        self.assertEqual(self.page.conn_status_lbl.text(), "🟢 Connected")
        self.assertEqual(self.page.server_ip_lbl.text(), "Server: 192.168.1.100")
        self.assertTrue(self.page.empty_offline.isHidden())
        self.assertTrue(not self.page.empty_no_peers.isHidden())

    def test_update_peers_rendering(self):
        """Verify receiving peer updates populates the list and updates the KPI."""
        self.page.set_connection_state(True, "10.0.0.1")
        
        peers = {"alice": 1000.0, "bob": 1050.0}
        uname_to_ip = {"alice": "127.0.0.2"}
        self.page.update_peers(peers, uname_to_ip)
        
        self.assertEqual(self.page.online_peers_count, 2)
        self.assertEqual(self.page.kpi_peers.val_lbl.text(), "2")
        
        self.assertTrue(self.page.empty_no_peers.isHidden())
        self.assertTrue(not self.page.scroll_area.isHidden())
        
        # Grid layout should have 2 items
        self.assertEqual(self.page.grid_layout.count(), 2)
        
        # Verify first peer card (alice should be online)
        card1 = self.page.grid_layout.itemAt(0).widget()
        self.assertIsInstance(card1, PeerCard)
        
    def test_search_filtering(self):
        """Verify client-side search filtering."""
        self.page.set_connection_state(True, "10.0.0.1")
        self.page.update_peers({"alice": 1.0, "bob": 1.0}, {})
        
        self.assertEqual(self.page.grid_layout.count(), 2)
        
        self.page.search_input.setText("ali")
        self.assertEqual(self.page.grid_layout.count(), 1)
        self.assertEqual(self.page.grid_layout.itemAt(0).widget().username, "alice")
        
        self.page.search_input.setText("nonexistent")
        self.assertEqual(self.page.grid_layout.count(), 0)
        self.assertTrue(not self.page.empty_no_results.isHidden())

    def test_update_transfers_and_shared_files(self):
        """Verify updating KPIs via transfers data."""
        self.page.update_shared_files_data(45, 1024, "/path")
        self.assertEqual(self.page.kpi_shared.val_lbl.text(), "45")
        
        transfers = {"h1": {"progress": 50.0, "status": "downloading"}}
        dirs = {"d1": {"progress": 100.0}}
        self.page.update_transfers_data(transfers, dirs)
        
        self.assertEqual(self.page.kpi_transfers.val_lbl.text(), "1")

    def test_peer_card_actions(self):
        """Verify Message and Search buttons emit correct signals."""
        self.page.set_connection_state(True, "10.0.0.1")
        self.page.update_peers({"charlie": 1.0}, {})
        
        card = self.page.grid_layout.itemAt(0).widget()
        
        msg_emitted = []
        search_emitted = []
        
        self.page.message_requested.connect(lambda u: msg_emitted.append(u))
        self.page.search_requested.connect(lambda u: search_emitted.append(u))
        
        card.btn_message.click()
        self.assertEqual(msg_emitted, ["charlie"])
        
        card.btn_search.click()
        self.assertEqual(search_emitted, ["charlie"])

    @patch("client.ui.PeerFlowMainWindow.HeartbeatWorker")
    @patch("client.ui.PeerFlowMainWindow.ReceiveHandler")
    @patch("client.ui.PeerFlowMainWindow.QThread")
    @patch("client.ui.PeerFlowMainWindow.client_send_socket")
    @patch("client.ui.PeerFlowMainWindow.client_recv_socket")
    def test_network_connection_state_integration(self, mock_recv, mock_send, mock_qthread, mock_recv_handler, mock_heartbeat):
        """Verify successful connection propagates to NetworkPage."""
        from PyQt5.QtWidgets import QMainWindow
        from client.ui.PeerFlowMainWindow import Ui_PeerFlowMainWindow
        from utils.types import HeaderCode
        
        mock_send.recv.return_value = HeaderCode.NEW_CONNECTION.value.encode("utf-8")
        
        win = QMainWindow()
        win.user_settings = {
            "uname": "TestUser",
            "server_ip": "172.20.10.5"
        }
        
        ui = Ui_PeerFlowMainWindow(win)
        
        self.assertEqual(ui.page_network.conn_status_lbl.text(), "🟢 Connected")
        self.assertEqual(ui.page_network.server_ip_lbl.text(), "Server: 172.20.10.5")
        win.deleteLater()


if __name__ == "__main__":
    unittest.main()
