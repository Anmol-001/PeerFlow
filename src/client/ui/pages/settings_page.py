"""Settings Page for PeerFlow."""

import json
import logging
import sys
from pathlib import Path

# Ensure src root is in sys.path
src_dir = str(Path(__file__).resolve().parent.parent.parent)
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ui.icons import get_svg_icon
from ui.pages.base_page import BasePage
from ui.theme import ThemeColors, ThemeMetrics, get_font
from utils.constants import RECV_FOLDER_PATH, SHARE_FOLDER_PATH, USER_SETTINGS_PATH
from utils.types import UserSettings


class SettingsPage(BasePage):
    """Settings configuration page for PeerFlow client."""

    settings_saved = pyqtSignal(dict)

    def __init__(self, user_settings: UserSettings = None, parent=None):
        super().__init__(parent)
        self.user_settings = user_settings or {}
        self._build_page()
        self.load_settings(self.user_settings)

    def _build_page(self):
        # --- General Settings Card ---
        card, layout = self.create_card("Client Preferences", "Manage storage locations, server connection, and notification settings", "settings")

        form = QFormLayout()
        form.setContentsMargins(10, 10, 10, 10)
        form.setSpacing(16)

        # Username
        lbl_username = QLabel("Display Username")
        lbl_username.setFont(get_font(9, bold=True))
        self.txt_username = QLineEdit()
        self.txt_username.setPlaceholderText("Enter your display name")
        self.txt_username.setFixedHeight(36)
        form.addRow(lbl_username, self.txt_username)

        # Server IP
        lbl_server = QLabel("Server IP Address")
        lbl_server.setFont(get_font(9, bold=True))
        self.txt_server_ip = QLineEdit()
        self.txt_server_ip.setPlaceholderText("e.g. 127.0.0.1 or 192.168.1.10")
        self.txt_server_ip.setFixedHeight(36)
        form.addRow(lbl_server, self.txt_server_ip)

        # Share Folder Path
        lbl_share = QLabel("Share Folder Path")
        lbl_share.setFont(get_font(9, bold=True))
        share_box = QWidget()
        share_layout = QHBoxLayout(share_box)
        share_layout.setContentsMargins(0, 0, 0, 0)
        share_layout.setSpacing(8)

        self.txt_share_path = QLineEdit()
        self.txt_share_path.setFixedHeight(36)
        share_layout.addWidget(self.txt_share_path)

        btn_browse_share = QPushButton("  Browse")
        btn_browse_share.setIcon(get_svg_icon("folder", normal_color=ThemeColors.TEXT_PRIMARY, size=16))
        btn_browse_share.setCursor(Qt.PointingHandCursor)
        btn_browse_share.setFixedHeight(36)
        btn_browse_share.clicked.connect(self._browse_share_folder)
        share_layout.addWidget(btn_browse_share)
        form.addRow(lbl_share, share_box)

        # Downloads Folder Path
        lbl_dl = QLabel("Downloads Folder Path")
        lbl_dl.setFont(get_font(9, bold=True))
        dl_box = QWidget()
        dl_layout = QHBoxLayout(dl_box)
        dl_layout.setContentsMargins(0, 0, 0, 0)
        dl_layout.setSpacing(8)

        self.txt_dl_path = QLineEdit()
        self.txt_dl_path.setFixedHeight(36)
        dl_layout.addWidget(self.txt_dl_path)

        btn_browse_dl = QPushButton("  Browse")
        btn_browse_dl.setIcon(get_svg_icon("folder", normal_color=ThemeColors.TEXT_PRIMARY, size=16))
        btn_browse_dl.setCursor(Qt.PointingHandCursor)
        btn_browse_dl.setFixedHeight(36)
        btn_browse_dl.clicked.connect(self._browse_downloads_folder)
        dl_layout.addWidget(btn_browse_dl)
        form.addRow(lbl_dl, dl_box)

        # Notifications
        lbl_notif = QLabel("System Notifications")
        lbl_notif.setFont(get_font(9, bold=True))
        self.chk_notifications = QCheckBox("Show desktop alerts when transfers finish or messages arrive")
        self.chk_notifications.setChecked(True)
        form.addRow(lbl_notif, self.chk_notifications)

        layout.addLayout(form)

        # Save Button Row
        btn_row = QHBoxLayout()
        btn_row.setContentsMargins(10, 10, 10, 10)
        btn_row.addStretch()

        self.btn_save = QPushButton("  Save Changes")
        self.btn_save.setIcon(get_svg_icon("check", normal_color="#FFFFFF", size=16))
        self.btn_save.setProperty("primary", True)
        self.btn_save.setCursor(Qt.PointingHandCursor)
        self.btn_save.setFixedHeight(40)
        self.btn_save.setFixedWidth(160)
        self.btn_save.clicked.connect(self.save_settings)
        btn_row.addWidget(self.btn_save)

        layout.addLayout(btn_row)
        self.content_layout.addWidget(card)
        self.content_layout.addStretch()

    def load_settings(self, settings: UserSettings):
        self.user_settings = settings
        self.txt_username.setText(settings.get("uname", ""))
        self.txt_server_ip.setText(settings.get("server_ip", ""))
        self.txt_share_path.setText(settings.get("share_folder_path", str(SHARE_FOLDER_PATH)))
        self.txt_dl_path.setText(settings.get("downloads_folder_path", str(RECV_FOLDER_PATH)))
        self.chk_notifications.setChecked(settings.get("show_notifications", True))

    def _browse_share_folder(self):
        path = QFileDialog.getExistingDirectory(self, "Select Share Folder", self.txt_share_path.text() or str(Path.home()))
        if path:
            self.txt_share_path.setText(path)

    def _browse_downloads_folder(self):
        path = QFileDialog.getExistingDirectory(self, "Select Downloads Folder", self.txt_dl_path.text() or str(Path.home()))
        if path:
            self.txt_dl_path.setText(path)

    def save_settings(self):
        old_uname = self.user_settings.get("uname", "")
        new_uname = self.txt_username.text().strip()
        
        self.user_settings["uname"] = new_uname
        self.user_settings["server_ip"] = self.txt_server_ip.text().strip()
        self.user_settings["share_folder_path"] = self.txt_share_path.text().strip()
        self.user_settings["downloads_folder_path"] = self.txt_dl_path.text().strip()
        self.user_settings["show_notifications"] = self.chk_notifications.isChecked()

        try:
            with USER_SETTINGS_PATH.open(mode="w") as f:
                json.dump(self.user_settings, f, indent=4, sort_keys=True)
            logging.info("Saved updated settings successfully.")
            self.settings_saved.emit(self.user_settings)
            
            if old_uname and old_uname != new_uname:
                QMessageBox.information(self, "Settings Saved", "Your settings have been updated successfully.\n\nNote: You have changed your username. Please restart the application or reconnect for this change to take effect on the server.")
            else:
                QMessageBox.information(self, "Settings Saved", "Your settings have been updated successfully.")
        except Exception as e:
            logging.error(f"Failed to save settings: {e}")
            QMessageBox.critical(self, "Error", f"Failed to save settings: {e}")
