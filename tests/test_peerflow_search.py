"""Automated Test Suite for PeerFlow Sprint 3: Modern Search Experience."""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

# Ensure paths
root_dir = Path(__file__).resolve().parent.parent
src_dir = root_dir / "src"
client_dir = src_dir / "client"
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))
if str(client_dir) not in sys.path:
    sys.path.insert(0, str(client_dir))

# Headless PyQt5 setup
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication, QMainWindow

app = QApplication.instance()
if app is None:
    app = QApplication(sys.argv)

from ui.pages.search_page import SearchPage, SearchResultCard, SearchState, resolve_file_type_info
from ui.PeerFlowMainWindow import Ui_PeerFlowMainWindow
from utils.types import ItemSearchResult


class TestPeerFlowSearchExperience(unittest.TestCase):
    """Unit and integration test cases for PeerFlow Search Page & Card components."""

    def setUp(self):
        self.sample_results: list[ItemSearchResult] = [
            {
                "owner": "rahul",
                "data": {
                    "name": "Operating_Systems_Concepts.pdf",
                    "path": "cs/textbooks/Operating_Systems_Concepts.pdf",
                    "type": "file",
                    "size": 18454938,
                    "hash": "a1b2c3d4e5",
                    "compression": 0,
                    "children": None,
                },
            },
            {
                "owner": "priya",
                "data": {
                    "name": "Operating_Systems_Concepts.pdf",
                    "path": "Operating_Systems_Concepts.pdf",
                    "type": "file",
                    "size": 18454938,
                    "hash": "a1b2c3d4e5",
                    "compression": 0,
                    "children": None,
                },
            },
            {
                "owner": "alex",
                "data": {
                    "name": "lecture_01_intro.mp4",
                    "path": "videos/lecture_01_intro.mp4",
                    "type": "file",
                    "size": 154829384,
                    "hash": "b2c3d4e5f6",
                    "compression": 0,
                    "children": None,
                },
            },
            {
                "owner": "alex",
                "data": {
                    "name": "dataset_archive.zip",
                    "path": "data/dataset_archive.zip",
                    "type": "file",
                    "size": 49204859,
                    "hash": "c3d4e5f6g7",
                    "compression": 0,
                    "children": None,
                },
            },
            {
                "owner": "rahul",
                "data": {
                    "name": "project_code",
                    "path": "projects/project_code",
                    "type": "directory",
                    "size": None,
                    "hash": None,
                    "compression": 0,
                    "children": [
                        {
                            "name": "main.py",
                            "path": "projects/project_code/main.py",
                            "type": "file",
                            "size": 4096,
                            "hash": "d4e5f6g7h8",
                            "compression": 0,
                            "children": None,
                        }
                    ],
                },
            },
        ]

    def test_file_type_resolver(self):
        """Verify extension and directory type resolution."""
        icon, label, cat = resolve_file_type_info({"name": "test.pdf", "type": "file"})
        self.assertEqual(cat, "file")
        self.assertEqual(icon, "file")
        self.assertIn("PDF", label)

        icon, label, cat = resolve_file_type_info({"name": "movie.mp4", "type": "file"})
        self.assertEqual(icon, "video")
        self.assertEqual(label, "Video")

        icon, label, cat = resolve_file_type_info({"name": "song.mp3", "type": "file"})
        self.assertEqual(icon, "audio")
        self.assertEqual(label, "Audio")

        icon, label, cat = resolve_file_type_info({"name": "photo.png", "type": "file"})
        self.assertEqual(icon, "image")
        self.assertEqual(label, "Image")

        icon, label, cat = resolve_file_type_info({"name": "bundle.zip", "type": "file"})
        self.assertEqual(icon, "archive")
        self.assertEqual(label, "Archive")

        icon, label, cat = resolve_file_type_info({"name": "my_folder", "type": "directory"})
        self.assertEqual(icon, "folder")
        self.assertEqual(cat, "directory")
        self.assertEqual(label, "Directory")

    def test_search_page_initial_state(self):
        """Verify SearchPage defaults to initial state with search bar and prompts."""
        page = SearchPage()
        self.assertEqual(page.state_stack.currentIndex(), 0)  # Initial State
        self.assertFalse(page.filter_bar.isVisible())
        self.assertFalse(page.toast_frame.isVisible())
        self.assertTrue(page.txt_search.isEnabled())
        self.assertTrue(page.btn_search.isEnabled())

    def test_search_triggered_by_button_and_enter(self):
        """Verify search is triggered via Enter key or Search button."""
        page = SearchPage()
        emitted_queries = []
        page.search_requested.connect(lambda q: emitted_queries.append(q))

        # Blank search does not emit
        page.txt_search.setText("   ")
        page._on_search_triggered()
        self.assertEqual(len(emitted_queries), 0)

        # Enter key triggers search
        page.txt_search.setText("operating systems")
        page._on_search_triggered()
        self.assertEqual(len(emitted_queries), 1)
        self.assertEqual(emitted_queries[0], "operating systems")
        self.assertEqual(page.state_stack.currentIndex(), 1)  # Searching State

    def test_search_results_rendering_and_duplicate_preservation(self):
        """Verify results rendering creates cards and preserves duplicate files across distinct peers."""
        page = SearchPage()
        page.current_query = "operating"
        page.set_search_results(self.sample_results)

        self.assertEqual(page.state_stack.currentIndex(), 2)  # Results State
        self.assertFalse(page.filter_bar.isHidden())
        self.assertEqual(len(page.all_results), 5)
        self.assertEqual(len(page.filtered_results), 5)

        # Verify filter counts in UI
        self.assertIn("5", page.btn_filter_all.text())
        self.assertIn("4", page.btn_filter_files.text())
        self.assertIn("1", page.btn_filter_folders.text())

        # Verify duplicate filenames with different owners are both rendered as distinct cards
        owners_found = []
        for i in range(page.results_layout.count()):
            widget = page.results_layout.itemAt(i).widget()
            if isinstance(widget, SearchResultCard):
                if widget.item_data.get("name") == "Operating_Systems_Concepts.pdf":
                    owners_found.append(widget.owner)

        self.assertEqual(len(owners_found), 2)
        self.assertIn("rahul", owners_found)
        self.assertIn("priya", owners_found)

    def test_client_side_filtering(self):
        """Verify client-side switching between All, Files, and Folders."""
        page = SearchPage()
        page.current_query = "data"
        page.set_search_results(self.sample_results)

        # Filter by Files
        page._set_filter("files")
        self.assertEqual(len(page.filtered_results), 4)
        for r in page.filtered_results:
            self.assertNotEqual(r.get("data", {}).get("type"), "directory")

        # Filter by Folders (directories)
        page._set_filter("directories")
        self.assertEqual(len(page.filtered_results), 1)
        self.assertEqual(page.filtered_results[0].get("data", {}).get("type"), "directory")
        self.assertEqual(page.filtered_results[0].get("data", {}).get("name"), "project_code")

        # Switch back to All
        page._set_filter("all")
        self.assertEqual(len(page.filtered_results), 5)

    def test_empty_results_state(self):
        """Verify empty results state is shown when 0 items returned."""
        page = SearchPage()
        page.set_search_results([])
        self.assertEqual(page.state_stack.currentIndex(), 3)  # Empty State
        self.assertTrue(page.filter_bar.isHidden())

    def test_offline_error_state(self):
        """Verify offline error state is displayed when offline or server returns error."""
        page = SearchPage()
        page.set_connection_state(False)
        self.assertEqual(page.state_stack.currentIndex(), 4)  # Offline State

        # Reconnect restores initial
        page.set_connection_state(True)
        self.assertEqual(page.state_stack.currentIndex(), 0)  # Initial State

        # Search error sets offline error state
        page.set_search_error("Connection refused")
        self.assertEqual(page.state_stack.currentIndex(), 4)

    def test_download_button_and_toast_banner(self):
        """Verify clicking download on card emits signal, queues button, and shows toast with navigation."""
        page = SearchPage()
        page.set_search_results(self.sample_results)

        downloaded_items = []
        page.download_requested.connect(lambda it: downloaded_items.append(it))

        nav_targets = []
        page.navigate_requested.connect(lambda t: nav_targets.append(t))

        # Find first card
        first_card = None
        for i in range(page.results_layout.count()):
            w = page.results_layout.itemAt(i).widget()
            if isinstance(w, SearchResultCard):
                first_card = w
                break

        self.assertIsNotNone(first_card)
        self.assertTrue(first_card.btn_download.isEnabled())

        # Click download
        first_card.btn_download.click()

        self.assertEqual(len(downloaded_items), 1)
        self.assertEqual(downloaded_items[0]["owner"], first_card.owner)
        self.assertFalse(first_card.btn_download.isEnabled())
        self.assertIn("Queued", first_card.btn_download.text())

        # Toast banner is visible
        self.assertFalse(page.toast_frame.isHidden())
        self.assertIn(first_card.item_data.get("name"), page.lbl_toast_msg.text())

        # Click View Transfers shortcut
        page.btn_view_transfers.click()
        self.assertEqual(len(nav_targets), 1)
        self.assertEqual(nav_targets[0], "transfers")

    # Without this, a real receive QThread starts and Qt aborts ("QThread: Destroyed while thread is still
    # running") when the window is garbage-collected during a later test.
    @patch("ui.PeerFlowMainWindow.Ui_PeerFlowMainWindow._init_network")
    def test_peerflow_main_window_search_integration(self, mock_init_network):
        """Verify PeerFlowMainWindow wires SearchPage signals, dispatches downloads and updates dashboard."""
        win = QMainWindow()
        win.user_settings = {
            "uname": "Tester",
            "server_ip": "",
            "share_folder_path": str(root_dir / "src"),
            "downloads_folder_path": str(root_dir / "src"),
        }
        ui = Ui_PeerFlowMainWindow(win)

        # Mock download_files to avoid actual network socket connections during unit test
        with patch.object(ui, "download_files") as mock_download:
            test_item = self.sample_results[0]
            ui.start_download_from_search(test_item)
            mock_download.assert_called_once()

        # Check that dashboard logged the transfer activity event
        events = ui.page_dashboard._activities
        self.assertTrue(any("Download started from search" in ev.get("title", "") for ev in events))


if __name__ == "__main__":
    unittest.main(verbosity=2)
