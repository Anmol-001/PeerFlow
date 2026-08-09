"""Automated Verification Suite for PeerFlow Application Shell (Sprint 1)."""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

# Add src and client to sys.path
root_dir = Path(__file__).resolve().parent.parent
if str(root_dir / "src") not in sys.path:
    sys.path.insert(0, str(root_dir / "src"))
if str(root_dir / "src" / "client") not in sys.path:
    sys.path.insert(0, str(root_dir / "src" / "client"))

from PyQt5.QtWidgets import QApplication, QMainWindow
from PyQt5.QtCore import Qt

from ui.theme import ThemeColors, get_app_stylesheet, get_font
from ui.icons import get_svg_pixmap, get_svg_icon
from ui.components.sidebar import SidebarWidget
from ui.components.topbar import TopBarWidget
from ui.pages import (
    DashboardPage,
    SearchPage,
    TransfersPage,
    MessagesPage,
    NetworkPage,
    SettingsPage,
)
from ui.StartWindow import Ui_StartWindow
from ui.PeerFlowMainWindow import Ui_PeerFlowMainWindow

# Provide a mock MainWindow to the test
class MockMainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.user_settings = {}
        self.ui = None
        self.setCentralWidget_calls = 0

    def setCentralWidget(self, widget):
        self.setCentralWidget_calls += 1
        super().setCentralWidget(widget)


class TestPeerFlowShell(unittest.TestCase):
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

    def test_theme_and_stylesheet(self):
        sheet = get_app_stylesheet()
        self.assertGreater(len(sheet), 500, "Stylesheet generated is too short")
        self.assertIn(ThemeColors.PRIMARY, sheet, "Primary color missing from stylesheet")

    def test_vector_svg_icons(self):
        for icon_name in ["brand", "dashboard", "search", "transfers", "messages", "network", "settings", "folder", "check"]:
            pm = get_svg_pixmap(icon_name, size=24)
            self.assertFalse(pm.isNull(), f"Pixmap for {icon_name} is null")
            ico = get_svg_icon(icon_name)
            self.assertFalse(ico.isNull(), f"Icon for {icon_name} is null")

    def test_sidebar_and_topbar(self):
        sidebar = SidebarWidget()
        topbar = TopBarWidget()
        
        received_pages = []
        sidebar.page_changed.connect(lambda p: received_pages.append(p))
        sidebar.navigate_to("transfers")
        self.assertEqual(received_pages, ["transfers"], f"Expected ['transfers'], got {received_pages}")
        self.assertEqual(sidebar.current_page, "transfers")

        topbar.set_title("Transfers", "Active download streams")
        self.assertEqual(topbar.lbl_title.text(), "Transfers")
        topbar.set_connection_status(True, "Connected", "127.0.0.1")
        self.assertEqual(topbar.lbl_connection.text(), "Connected")

    def test_content_stack_pages(self):
        dp = DashboardPage()
        sp = SearchPage()
        tp = TransfersPage()
        mp = MessagesPage()
        np = NetworkPage()
        stp = SettingsPage({"uname": "TestUser", "server_ip": "127.0.0.1"})

        self.assertIsNotNone(dp.card_peers)
        self.assertIsNotNone(sp.txt_search)
        self.assertIsNotNone(tp.content_layout)
        self.assertIsNotNone(mp.content_layout)
        self.assertIsNotNone(np.content_layout)
        self.assertEqual(stp.txt_server_ip.text(), "127.0.0.1")
        self.assertEqual(stp.txt_username.text(), "TestUser")

    @patch("ui.PeerFlowMainWindow.Ui_PeerFlowMainWindow._init_network")
    def test_main_window_shell_and_navigation(self, mock_init_network):
        win = QMainWindow()
        win.user_settings = {
            "uname": "TestUser",
            "server_ip": "",
            "share_folder_path": "",
            "downloads_folder_path": "",
        }
        ui = Ui_PeerFlowMainWindow(win)
        self.assertEqual(win.windowTitle(), "PeerFlow")
        self.assertEqual(win.minimumWidth(), 1050)
        self.assertEqual(win.minimumHeight(), 680)

        for page_key in ["dashboard", "search", "transfers", "messages", "network", "settings"]:
            ui.sidebar.navigate_to(page_key)
            expected_idx = ui.pages_map[page_key][1]
            self.assertEqual(ui.content_stack.currentIndex(), expected_idx, f"Page index mismatch for {page_key}")
            self.assertEqual(ui.topbar.lbl_title.text(), ui.PAGE_TITLES[page_key][0])
            
        win.deleteLater()
        QApplication.processEvents()

    def test_startup_windows(self):
        """Verify the new two-step startup wizard initializes and works correctly."""
        
        main_window = MockMainWindow()
        
        # 1. StartWindow initializes
        start_window = Ui_StartWindow(main_window)
        self.assertIsNotNone(start_window)
        
        # Verify Username step
        self.assertEqual(start_window.stack.currentIndex(), 0)
        self.assertEqual(start_window.txt_username.text(), "")
        
        # Test empty username rejected
        start_window.txt_username.setText("")
        start_window.btn_continue.click()
        self.assertEqual(start_window.stack.currentIndex(), 0)
        self.assertTrue("Please enter a username" in start_window.lbl_error_u.text())
        
        # Test valid username proceeds
        start_window.txt_username.setText("TestUser")
        start_window.btn_continue.click()
        self.assertEqual(start_window.stack.currentIndex(), 1)
        self.assertEqual(main_window.user_settings["uname"], "TestUser")
        
        # Verify Server IP step
        self.assertEqual(start_window.txt_server.text(), "")
        
        # Test back button
        start_window.btn_back.click()
        self.assertEqual(start_window.stack.currentIndex(), 0)
        start_window.btn_continue.click()
        self.assertEqual(start_window.stack.currentIndex(), 1)
        
        # Test empty server IP rejected
        start_window.txt_server.setText("")
        start_window.btn_connect.click()
        self.assertEqual(start_window.stack.currentIndex(), 1)
        self.assertTrue("Please enter a server IP" in start_window.lbl_error_s.text())
        
        # Note: We won't test the actual connection click completely because it blocks
        # and requires the socket to be running. We just verify the UI works.

    @patch("ui.pages.settings_page.USER_SETTINGS_PATH")
    def test_settings_page_username_change(self, mock_path):
        from unittest.mock import MagicMock
        mock_file = MagicMock()
        mock_path.open.return_value.__enter__.return_value = mock_file
        
        stp = SettingsPage({"uname": "TestUser", "server_ip": "127.0.0.1", "share_folder_path": "", "downloads_folder_path": "", "show_notifications": True})
        
        emitted = []
        stp.settings_saved.connect(lambda s: emitted.append(s.copy()))
        
        stp.txt_username.setText("NewUser")
        
        with patch("ui.pages.settings_page.QMessageBox"):
            stp.save_settings()
            
        self.assertEqual(emitted[0]["uname"], "NewUser")
        
        write_calls = "".join(str(call.args[0]) for call in mock_file.write.call_args_list if call.args)
        self.assertIn('"uname": "NewUser"', write_calls)


if __name__ == "__main__":
    unittest.main()
