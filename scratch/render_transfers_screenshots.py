"""Renders screenshots of TransfersPage in various states for visual verification."""

import os
import sys
import time
from pathlib import Path
from unittest.mock import patch

root_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root_dir / "src"))
sys.path.insert(0, str(root_dir / "src" / "client"))

from PyQt5.QtCore import Qt, QSize
from PyQt5.QtWidgets import QApplication, QMainWindow

from ui.theme import get_app_stylesheet
from ui.PeerFlowMainWindow import Ui_PeerFlowMainWindow
from ui.pages.transfers_page import TransfersPage
from utils.types import TransferStatus


def main():
    app = QApplication.instance()
    if not app:
        app = QApplication(sys.argv)
    app.setStyleSheet(get_app_stylesheet())

    output_dir = Path(r"C:\Users\lenovo\.gemini\antigravity-ide\brain\5bd7ae9d-70ec-45c7-9c8c-722033ac1188")
    output_dir.mkdir(parents=True, exist_ok=True)

    with patch.object(Ui_PeerFlowMainWindow, "_init_network", return_value=None):
        win = QMainWindow()
        win.resize(1100, 720)
        win.user_settings = {
            "uname": "Alex",
            "server_ip": "192.168.1.100",
            "share_folder_path": "C:/Users/Alex/Shared",
            "downloads_folder_path": "C:/Users/Alex/Downloads",
        }
        ui = Ui_PeerFlowMainWindow(win)
        ui.sidebar.navigate_to("transfers")
        win.show()
        app.processEvents()

        # 1. Capture Empty State
        pix_empty = win.grab()
        pix_empty.save(str(output_dir / "transfers_empty_state.png"))
        print("Saved transfers_empty_state.png")

        # 2. Add realistic active, paused, completed, and failed transfers
        p1 = Path("C:/Users/Alex/AppData/Local/Temp/PeerFlow/sarah/Avatar_4K_HDR.mkv")
        ui.page_transfers.add_or_update_transfer(
            path=p1,
            name="Avatar_4K_HDR.mkv",
            direction="download",
            peer="sarah",
            current_bytes=4_294_967_296,
            total_bytes=8_589_934_592,
            status=TransferStatus.DOWNLOADING,
        )
        # Set realistic speed and ETA on card for display
        if str(p1) in ui.page_transfers.cards_map:
            ui.page_transfers.cards_map[str(p1)].update_data(
                current_bytes=4_294_967_296,
                total_bytes=8_589_934_592,
                status=TransferStatus.DOWNLOADING,
                speed_bps=12.4 * 1024 * 1024,
                eta_seconds=346,
            )

        p2 = Path("C:/Users/Alex/AppData/Local/Temp/PeerFlow/michael/Dataset_DeepLearning_v3.tar.gz")
        ui.page_transfers.add_or_update_transfer(
            path=p2,
            name="Dataset_DeepLearning_v3.tar.gz",
            direction="download",
            peer="michael",
            current_bytes=1_200_000_000,
            total_bytes=3_600_000_000,
            status=TransferStatus.PAUSED,
        )

        p3 = Path("C:/Users/Alex/AppData/Local/Temp/PeerFlow/elena/Product_Demo_2026.mp4")
        ui.page_transfers.add_or_update_transfer(
            path=p3,
            name="Product_Demo_2026.mp4",
            direction="download",
            peer="elena",
            current_bytes=480_000_000,
            total_bytes=480_000_000,
            status=TransferStatus.COMPLETED,
            final_path="C:/Users/Alex/Downloads/Product_Demo_2026.mp4",
        )

        p4 = Path("C:/Users/Alex/Shared/Research_Paper_Draft.pdf")
        ui.page_transfers.add_or_update_transfer(
            path=p4,
            name="Research_Paper_Draft.pdf",
            direction="upload",
            peer="david",
            current_bytes=15_400_000,
            total_bytes=15_400_000,
            status=TransferStatus.COMPLETED,
        )

        p5 = Path("C:/Users/Alex/AppData/Local/Temp/PeerFlow/unknown_node/Large_Model_Weights.bin")
        ui.page_transfers.add_or_update_transfer(
            path=p5,
            name="Large_Model_Weights.bin",
            direction="download",
            peer="unknown_node",
            current_bytes=520_000_000,
            total_bytes=2_100_000_000,
            status=TransferStatus.FAILED,
            error_message="Peer connection timed out (TCP RST)",
        )

        app.processEvents()
        time.sleep(0.1)
        app.processEvents()

        # Capture Populated Active State
        pix_populated = win.grab()
        pix_populated.save(str(output_dir / "transfers_populated_state.png"))
        print("Saved transfers_populated_state.png")

        # 3. Filter by Completed
        ui.page_transfers._on_filter_changed("Completed")
        ui.page_transfers.tab_buttons["Completed"].setChecked(True)
        ui.page_transfers.tab_buttons["All"].setChecked(False)
        app.processEvents()
        time.sleep(0.1)
        app.processEvents()

        pix_completed = win.grab()
        pix_completed.save(str(output_dir / "transfers_completed_filtered_state.png"))
        print("Saved transfers_completed_filtered_state.png")

        win.close()


if __name__ == "__main__":
    main()
