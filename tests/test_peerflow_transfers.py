"""Automated Verification Suite for PeerFlow Transfers Center (Sprint 4)."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

# Ensure paths
root_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root_dir / "src"))
sys.path.insert(0, str(root_dir / "src" / "client"))

from PyQt5.QtCore import Qt, QMutex
from PyQt5.QtWidgets import QApplication, QMainWindow

from ui.pages.transfers_page import (
    TransferCard,
    TransfersPage,
    format_transfer_eta,
    format_transfer_speed,
    get_transfer_file_icon,
)
from ui.PeerFlowMainWindow import Ui_PeerFlowMainWindow
import ui.PeerFlowMainWindow as pfmw
from utils.types import TransferStatus, UserSettings


class TestPeerFlowTransfersExperience(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance()
        if not cls.app:
            cls.app = QApplication(sys.argv)

    def test_helpers_formatters_and_icons(self):
        """Verify speed, ETA and icon formatting utilities."""
        # Speed formatter
        self.assertEqual(format_transfer_speed(0), "--")
        self.assertEqual(format_transfer_speed(500), "500 B/s")
        self.assertEqual(format_transfer_speed(1536), "1.5 KB/s")
        self.assertEqual(format_transfer_speed(5 * 1024 * 1024), "5.0 MB/s")

        # ETA formatter
        self.assertEqual(format_transfer_eta(None), "--")
        self.assertEqual(format_transfer_eta(-5), "--")
        self.assertEqual(format_transfer_eta(45), "45 sec remaining")
        self.assertEqual(format_transfer_eta(125), "2m 05s remaining")
        self.assertEqual(format_transfer_eta(3665), "1h 01m remaining")

        # Icon resolver
        ic, _ = get_transfer_file_icon("video.mp4")
        self.assertEqual(ic, "video")
        ic, _ = get_transfer_file_icon("song.mp3")
        self.assertEqual(ic, "audio")
        ic, _ = get_transfer_file_icon("photo.png")
        self.assertEqual(ic, "image")
        ic, _ = get_transfer_file_icon("archive.zip")
        self.assertEqual(ic, "archive")
        ic, _ = get_transfer_file_icon("main.py")
        self.assertEqual(ic, "code")
        ic, _ = get_transfer_file_icon("document.pdf")
        self.assertEqual(ic, "file")

    def test_transfer_card_states_and_actions(self):
        """Verify TransferCard UI elements, progress, and button visibility per status."""
        test_path = Path("/mock/temp/alice/movie.mp4")
        card = TransferCard(
            path=test_path,
            name="movie.mp4",
            direction="download",
            peer="alice",
            current_bytes=25 * 1024 * 1024,
            total_bytes=100 * 1024 * 1024,
            status=TransferStatus.DOWNLOADING,
            speed_bps=2.5 * 1024 * 1024,
            eta_seconds=30,
        )

        self.assertEqual(card.name_lbl.text(), "movie.mp4")
        self.assertIn("alice", card.meta_lbl.text())
        self.assertEqual(card.pct_lbl.text(), "25%")
        self.assertEqual(card.progress_bar.value(), 2500)
        self.assertEqual(card.status_pill.text(), "DOWNLOADING")
        self.assertFalse(card.btn_pause.isHidden())
        self.assertFalse(card.btn_cancel.isHidden())
        self.assertTrue(card.btn_resume.isHidden())
        self.assertTrue(card.btn_open_folder.isHidden())

        # Update to Paused
        card.update_data(
            current_bytes=25 * 1024 * 1024,
            total_bytes=100 * 1024 * 1024,
            status=TransferStatus.PAUSED,
        )
        self.assertEqual(card.status_pill.text(), "PAUSED")
        self.assertTrue(card.btn_pause.isHidden())
        self.assertFalse(card.btn_resume.isHidden())
        self.assertFalse(card.btn_cancel.isHidden())

        # Update to Completed
        card.update_data(
            current_bytes=100 * 1024 * 1024,
            total_bytes=100 * 1024 * 1024,
            status=TransferStatus.COMPLETED,
            final_path="/mock/downloads/movie.mp4",
        )
        self.assertEqual(card.pct_lbl.text(), "100%")
        self.assertEqual(card.progress_bar.value(), 10000)
        self.assertEqual(card.status_pill.text(), "COMPLETED")
        self.assertFalse(card.btn_open_folder.isHidden())
        self.assertFalse(card.btn_dismiss.isHidden())
        self.assertTrue(card.btn_pause.isHidden())
        self.assertTrue(card.btn_resume.isHidden())

        # Update to Failed
        card.update_data(
            current_bytes=50 * 1024 * 1024,
            total_bytes=100 * 1024 * 1024,
            status=TransferStatus.FAILED,
            error_message="Network socket timeout",
        )
        self.assertEqual(card.status_pill.text(), "FAILED")
        self.assertFalse(card.btn_retry.isHidden())
        self.assertFalse(card.btn_dismiss.isHidden())

    def test_transfers_page_tab_filtering_and_kpis(self):
        """Verify tab buttons count calculation, filter switching, and top summary KPIs."""
        page = TransfersPage()

        # Initially empty
        self.assertEqual(len(page.cards_map), 0)
        self.assertFalse(page.empty_box.isHidden())
        self.assertEqual(page.card_active.val_lbl.text(), "0")
        self.assertEqual(page.card_downloaded.val_lbl.text(), "--")

        # Add active download
        p1 = Path("/mock/temp/peer1/video.mp4")
        page.add_or_update_transfer(
            path=p1,
            name="video.mp4",
            direction="download",
            peer="peer1",
            current_bytes=50 * 1024 * 1024,
            total_bytes=100 * 1024 * 1024,
            status=TransferStatus.DOWNLOADING,
        )

        # Add completed download
        p2 = Path("/mock/temp/peer2/doc.pdf")
        page.add_or_update_transfer(
            path=p2,
            name="doc.pdf",
            direction="download",
            peer="peer2",
            current_bytes=10 * 1024 * 1024,
            total_bytes=10 * 1024 * 1024,
            status=TransferStatus.COMPLETED,
        )

        # Add failed upload
        p3 = Path("/mock/uploads/backup.zip")
        page.add_or_update_transfer(
            path=p3,
            name="backup.zip",
            direction="upload",
            peer="peer3",
            current_bytes=20 * 1024 * 1024,
            total_bytes=50 * 1024 * 1024,
            status=TransferStatus.FAILED,
        )

        self.assertEqual(len(page.cards_map), 3)
        self.assertTrue(page.empty_box.isHidden())

        # Check tab count labels
        self.assertIn("(3)", page.tab_buttons["All"].text())
        self.assertIn("(2)", page.tab_buttons["Downloads"].text())
        self.assertIn("(1)", page.tab_buttons["Uploads"].text())
        self.assertIn("(1)", page.tab_buttons["Active"].text())
        self.assertIn("(1)", page.tab_buttons["Completed"].text())
        self.assertIn("(1)", page.tab_buttons["Failed"].text())

        # Check KPI summary
        self.assertEqual(page.card_active.val_lbl.text(), "1")
        self.assertEqual(page.card_downloaded.val_lbl.text(), "10.0 MB")

        # Test filtering
        page._on_filter_changed("Active")
        self.assertFalse(page.cards_map[str(p1)].isHidden())
        self.assertTrue(page.cards_map[str(p2)].isHidden())
        self.assertTrue(page.cards_map[str(p3)].isHidden())

        page._on_filter_changed("Completed")
        self.assertTrue(page.cards_map[str(p1)].isHidden())
        self.assertFalse(page.cards_map[str(p2)].isHidden())
        self.assertTrue(page.cards_map[str(p3)].isHidden())

        page._on_filter_changed("Failed")
        self.assertTrue(page.cards_map[str(p1)].isHidden())
        self.assertTrue(page.cards_map[str(p2)].isHidden())
        self.assertFalse(page.cards_map[str(p3)].isHidden())

        page._on_filter_changed("Uploads")
        self.assertTrue(page.cards_map[str(p1)].isHidden())
        self.assertTrue(page.cards_map[str(p2)].isHidden())
        self.assertFalse(page.cards_map[str(p3)].isHidden())

    def test_transfers_page_signals_emission(self):
        """Verify user actions on transfer cards bubble up through TransfersPage signals."""
        page = TransfersPage()
        p1 = Path("/mock/temp/peer1/song.mp3")
        page.add_or_update_transfer(
            path=p1,
            name="song.mp3",
            direction="download",
            peer="peer1",
            current_bytes=2 * 1024 * 1024,
            total_bytes=10 * 1024 * 1024,
            status=TransferStatus.DOWNLOADING,
        )

        card = page.cards_map[str(p1)]

        paused_signals = []
        resumed_signals = []
        cancelled_signals = []
        folder_signals = []
        retry_signals = []

        page.pause_requested.connect(paused_signals.append)
        page.resume_requested.connect(resumed_signals.append)
        page.cancel_requested.connect(cancelled_signals.append)
        page.open_folder_requested.connect(folder_signals.append)
        page.retry_requested.connect(retry_signals.append)

        # Click pause
        card.btn_pause.click()
        self.assertEqual(paused_signals, [p1])

        # Switch to paused and click resume
        card.update_data(current_bytes=2 * 1024 * 1024, total_bytes=10 * 1024 * 1024, status=TransferStatus.PAUSED)
        card.btn_resume.click()
        self.assertEqual(resumed_signals, [p1])

        # Click cancel
        card.btn_cancel.click()
        self.assertEqual(cancelled_signals, [p1])

        # Switch to completed and click open folder
        card.update_data(current_bytes=10 * 1024 * 1024, total_bytes=10 * 1024 * 1024, status=TransferStatus.COMPLETED, final_path="/downloads")
        card.btn_open_folder.click()
        self.assertEqual(folder_signals, ["/downloads"])

        # Switch to failed and click retry
        card.update_data(current_bytes=2 * 1024 * 1024, total_bytes=10 * 1024 * 1024, status=TransferStatus.FAILED)
        card.btn_retry.click()
        self.assertEqual(retry_signals, [p1])

    def test_transfers_page_remove_and_dismiss(self):
        """Verify removing transfers and dismissing cards clears UI properly."""
        page = TransfersPage()
        p1 = Path("/mock/temp/peer1/photo.jpg")
        page.add_or_update_transfer(
            path=p1,
            name="photo.jpg",
            direction="download",
            peer="peer1",
            current_bytes=1024,
            total_bytes=1024,
            status=TransferStatus.COMPLETED,
        )
        self.assertEqual(len(page.cards_map), 1)

        card = page.cards_map[str(p1)]
        card.btn_dismiss.click()

        self.assertEqual(len(page.cards_map), 0)
        self.assertFalse(page.empty_box.isHidden())

    def test_peerflow_main_window_transfers_integration(self):
        """Verify PeerFlowMainWindow transfer slots, callbacks, and progress handling."""
        with patch.object(Ui_PeerFlowMainWindow, "_init_network", return_value=None):
            win = QMainWindow()
            win.user_settings = {
                "uname": "Tester",
                "server_ip": "127.0.0.1",
                "share_folder_path": "",
                "downloads_folder_path": "/mock/downloads",
            }
            ui = Ui_PeerFlowMainWindow(win)

            # 1. Test on_file_progress_started
            mock_path = Path("/mock/temp/bob/archive.zip")
            ui.on_file_progress_started((mock_path, 50 * 1024 * 1024, True))
            self.assertIn(str(mock_path), ui.page_transfers.cards_map)
            card = ui.page_transfers.cards_map[str(mock_path)]
            self.assertEqual(card.name_lbl.text(), "archive.zip")
            self.assertEqual(card.status, TransferStatus.DOWNLOADING)

            # 2. Test on_file_progress_updated
            pfmw.transfer_progress[mock_path] = {
                "progress": 25 * 1024 * 1024,
                "status": TransferStatus.DOWNLOADING,
            }
            ui.on_file_progress_updated(mock_path)
            self.assertEqual(card.pct_lbl.text(), "50%")

            # 3. Test pause_download
            ui.pause_download(mock_path)
            self.assertEqual(card.status, TransferStatus.PAUSED)
            self.assertEqual(pfmw.transfer_progress[mock_path]["status"], TransferStatus.PAUSED)

            # 4. Test on_file_download_finished
            ui.on_file_download_finished(mock_path)
            self.assertEqual(card.status, TransferStatus.COMPLETED)
            self.assertEqual(card.pct_lbl.text(), "100%")

            # 5. Test cancel_download
            ui.cancel_download(mock_path)
            self.assertNotIn(str(mock_path), ui.page_transfers.cards_map)

    def test_directory_transfer_progress_sync(self):
        """Verify directory downloads aggregation and completion updates."""
        with patch.object(Ui_PeerFlowMainWindow, "_init_network", return_value=None):
            win = QMainWindow()
            win.user_settings = {
                "uname": "Tester",
                "server_ip": "127.0.0.1",
                "downloads_folder_path": "/mock/downloads",
            }
            ui = Ui_PeerFlowMainWindow(win)

            dir_path = Path("/mock/temp/alice/MyAlbum")
            pfmw.dir_progress[dir_path] = {
                "current": 0,
                "total": 100 * 1024 * 1024,
                "status": TransferStatus.DOWNLOADING,
                "mutex": QMutex(),
            }

            # Increment directory progress by 40MB
            ui.on_dir_progress_updated((dir_path, 40 * 1024 * 1024))
            self.assertIn(str(dir_path), ui.page_transfers.cards_map)
            card = ui.page_transfers.cards_map[str(dir_path)]
            self.assertEqual(card.pct_lbl.text(), "40%")
            self.assertEqual(card.status, TransferStatus.DOWNLOADING)

            # Increment to full completion (+60MB)
            ui.on_dir_progress_updated((dir_path, 60 * 1024 * 1024))
            self.assertEqual(card.pct_lbl.text(), "100%")
            self.assertEqual(card.status, TransferStatus.COMPLETED)

    def test_restore_incomplete_transfers_on_startup(self):
        """Verify incomplete downloads found in TEMP folder are restored in PAUSED state."""
        with patch.object(Ui_PeerFlowMainWindow, "_init_network", return_value=None):
            mock_incomplete = {
                Path("/mock/temp/charlie/dataset.csv"): {
                    "progress": 5 * 1024 * 1024,
                    "status": TransferStatus.PAUSED,
                }
            }
            with patch("ui.PeerFlowMainWindow.generate_transfer_progress", return_value=mock_incomplete):
                win = QMainWindow()
                win.user_settings = {"uname": "Tester", "server_ip": "127.0.0.1"}
                ui = Ui_PeerFlowMainWindow(win)

                card_key = str(Path("/mock/temp/charlie/dataset.csv"))
                self.assertIn(card_key, ui.page_transfers.cards_map)
                card = ui.page_transfers.cards_map[card_key]
                self.assertEqual(card.status, TransferStatus.PAUSED)
                self.assertEqual(card.name_lbl.text(), "dataset.csv")


if __name__ == "__main__":
    unittest.main()
