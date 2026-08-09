"""Transfers Center Page and Components for PeerFlow."""

import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional

from PyQt5.QtCore import QSize, Qt, pyqtSignal
from PyQt5.QtGui import QCursor, QDesktopServices, QFont
from PyQt5.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ui.icons import get_svg_icon, get_svg_pixmap
from ui.pages.base_page import BasePage
from ui.theme import ThemeColors, ThemeMetrics, get_font
from utils.helpers import convert_size
from utils.types import TransferStatus


def get_transfer_file_icon(name: str) -> tuple[str, str]:
    """Resolves (icon_name, accent_color) based on file extension."""
    nl = name.lower()
    if nl.endswith((".mp4", ".mkv", ".avi", ".mov", ".flv", ".webm")):
        return "video", ThemeColors.PRIMARY
    elif nl.endswith((".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a")):
        return "audio", "#EC4899"
    elif nl.endswith((".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".svg", ".ico")):
        return "image", ThemeColors.SUCCESS
    elif nl.endswith((".zip", ".tar", ".gz", ".rar", ".7z", ".bz2", ".xz")):
        return "archive", ThemeColors.WARNING
    elif nl.endswith((".py", ".js", ".ts", ".html", ".css", ".json", ".cpp", ".c", ".rs", ".go", ".sh", ".bat")):
        return "code", ThemeColors.INFO
    elif nl.endswith((".pdf", ".doc", ".docx", ".txt", ".md", ".rtf", ".odt", ".csv", ".xml", ".yaml", ".yml")):
        return "file", "#8B5CF6"
    elif "." not in nl:
        return "folder", ThemeColors.PRIMARY
    return "file", ThemeColors.TEXT_SECONDARY


def format_transfer_speed(speed_bps: float) -> str:
    """Formats transfer speed in human-readable B/s, KB/s, or MB/s."""
    if speed_bps <= 0:
        return "--"
    if speed_bps >= 1024 * 1024:
        return f"{speed_bps / (1024 * 1024):.1f} MB/s"
    if speed_bps >= 1024:
        return f"{speed_bps / 1024:.1f} KB/s"
    return f"{int(speed_bps)} B/s"


def format_transfer_eta(eta_seconds: Optional[float]) -> str:
    """Formats ETA in human-readable time remaining."""
    if eta_seconds is None or eta_seconds <= 0 or eta_seconds > 86400 * 7:
        return "--"
    eta_int = int(eta_seconds)
    if eta_int < 60:
        return f"{eta_int} sec remaining"
    minutes = eta_int // 60
    seconds = eta_int % 60
    if minutes < 60:
        return f"{minutes}m {seconds:02d}s remaining"
    hours = minutes // 60
    remaining_mins = minutes % 60
    return f"{hours}h {remaining_mins:02d}m remaining"


class TransferCard(QFrame):
    """Modern, high-performance transfer item card widget."""

    pause_clicked = pyqtSignal(object)
    resume_clicked = pyqtSignal(object)
    cancel_clicked = pyqtSignal(object)
    open_folder_clicked = pyqtSignal(str)
    retry_clicked = pyqtSignal(object)
    dismiss_clicked = pyqtSignal(object)

    def __init__(
        self,
        path: Any,
        name: str,
        direction: str = "download",  # "download" or "upload"
        peer: str = "",
        current_bytes: int = 0,
        total_bytes: int = 0,
        status: TransferStatus = TransferStatus.DOWNLOADING,
        speed_bps: float = 0.0,
        eta_seconds: Optional[float] = None,
        error_message: str = "",
        final_path: str = "",
        parent=None,
    ):
        super().__init__(parent)
        self.path = path
        self.name = name
        self.direction = direction
        self.peer = peer
        self.current_bytes = current_bytes
        self.total_bytes = total_bytes
        self.status = status
        self.speed_bps = speed_bps
        self.eta_seconds = eta_seconds
        self.error_message = error_message
        self.final_path = final_path

        self._build_ui()
        self.update_data(current_bytes, total_bytes, status, speed_bps, eta_seconds, error_message, final_path)

    def _build_ui(self):
        self.setObjectName("TransferCard")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setStyleSheet(f"""
            QFrame#TransferCard {{
                background-color: {ThemeColors.SURFACE};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_MD};
            }}
            QFrame#TransferCard:hover {{
                border-color: {ThemeColors.BORDER_LIGHT};
                background-color: {ThemeColors.SURFACE_ELEVATED};
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(10)

        # Top Header Row: [Icon Box] [Title + Subtitle Layout] [Stretch] [Status Pill] [Percent Label]
        header_row = QHBoxLayout()
        header_row.setSpacing(12)

        # File Category Icon container
        self.icon_box = QWidget()
        self.icon_box.setFixedSize(38, 38)
        self.icon_box.setStyleSheet(f"""
            background-color: {ThemeColors.SURFACE_ELEVATED};
            border: 1px solid {ThemeColors.BORDER};
            border-radius: {ThemeMetrics.RADIUS_SM};
        """)
        ib_layout = QHBoxLayout(self.icon_box)
        ib_layout.setContentsMargins(0, 0, 0, 0)
        ib_layout.setAlignment(Qt.AlignCenter)

        icon_name, icon_color = get_transfer_file_icon(self.name)
        self.file_icon = QLabel()
        self.file_icon.setPixmap(get_svg_pixmap(icon_name, color=icon_color, size=20))
        ib_layout.addWidget(self.file_icon)
        header_row.addWidget(self.icon_box)

        # Filename & Peer info layout
        info_col = QVBoxLayout()
        info_col.setSpacing(3)

        self.name_lbl = QLabel(self.name)
        self.name_lbl.setFont(get_font(10, bold=True))
        self.name_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY};")
        self.name_lbl.setToolTip(str(self.path))
        info_col.addWidget(self.name_lbl)

        sub_row = QHBoxLayout()
        sub_row.setSpacing(6)

        # Direction indicator dot
        self.dir_dot = QLabel("•")
        self.dir_dot.setFont(get_font(8, bold=True))
        sub_row.addWidget(self.dir_dot)

        self.meta_lbl = QLabel()
        self.meta_lbl.setFont(get_font(9))
        self.meta_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_SECONDARY};")
        sub_row.addWidget(self.meta_lbl)
        sub_row.addStretch()

        info_col.addLayout(sub_row)
        header_row.addLayout(info_col, stretch=1)

        # Status Badge Pill
        self.status_pill = QLabel()
        self.status_pill.setFont(get_font(8, bold=True))
        self.status_pill.setAlignment(Qt.AlignCenter)
        header_row.addWidget(self.status_pill)

        # Percentage Text Label
        self.pct_lbl = QLabel("0%")
        self.pct_lbl.setFont(get_font(11, bold=True))
        self.pct_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY};")
        self.pct_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.pct_lbl.setMinimumWidth(50)
        header_row.addWidget(self.pct_lbl)

        layout.addLayout(header_row)

        # Center: Progress Bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 10000)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(6)
        self.progress_bar.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        layout.addWidget(self.progress_bar)

        # Bottom Footer Row: [Bytes transferred / total] [Speed • ETA] [Stretch] [Action Buttons]
        footer_row = QHBoxLayout()
        footer_row.setSpacing(12)

        self.size_lbl = QLabel("0 B / 0 B")
        self.size_lbl.setFont(get_font(9))
        self.size_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_SECONDARY};")
        footer_row.addWidget(self.size_lbl)

        self.stats_lbl = QLabel("--")
        self.stats_lbl.setFont(get_font(9))
        self.stats_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED};")
        footer_row.addWidget(self.stats_lbl)

        footer_row.addStretch()

        # Action Buttons Container
        self.btn_pause = QPushButton("Pause")
        self.btn_pause.setFont(get_font(8, bold=True))
        self.btn_pause.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_pause.setIcon(get_svg_icon("pause", normal_color=ThemeColors.TEXT_PRIMARY, size=12))
        self.btn_pause.setStyleSheet(f"""
            QPushButton {{
                background-color: {ThemeColors.SURFACE_ELEVATED};
                color: {ThemeColors.TEXT_PRIMARY};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_SM};
                padding: 4px 10px;
            }}
            QPushButton:hover {{
                background-color: {ThemeColors.SURFACE_HOVER};
                border-color: {ThemeColors.BORDER_LIGHT};
            }}
        """)
        self.btn_pause.clicked.connect(lambda: self.pause_clicked.emit(self.path))
        footer_row.addWidget(self.btn_pause)

        self.btn_resume = QPushButton("Resume")
        self.btn_resume.setFont(get_font(8, bold=True))
        self.btn_resume.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_resume.setIcon(get_svg_icon("play", normal_color="#FFFFFF", size=12))
        self.btn_resume.setStyleSheet(f"""
            QPushButton {{
                background-color: {ThemeColors.PRIMARY};
                color: #FFFFFF;
                border: none;
                border-radius: {ThemeMetrics.RADIUS_SM};
                padding: 4px 10px;
            }}
            QPushButton:hover {{
                background-color: {ThemeColors.PRIMARY_HOVER};
            }}
        """)
        self.btn_resume.clicked.connect(lambda: self.resume_clicked.emit(self.path))
        footer_row.addWidget(self.btn_resume)

        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setFont(get_font(8))
        self.btn_cancel.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_cancel.setIcon(get_svg_icon("close", normal_color=ThemeColors.TEXT_MUTED, size=12))
        self.btn_cancel.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {ThemeColors.TEXT_MUTED};
                border: 1px solid transparent;
                border-radius: {ThemeMetrics.RADIUS_SM};
                padding: 4px 8px;
            }}
            QPushButton:hover {{
                background-color: rgba(239, 68, 68, 0.15);
                color: {ThemeColors.DANGER};
                border-color: {ThemeColors.DANGER};
            }}
        """)
        self.btn_cancel.clicked.connect(lambda: self.cancel_clicked.emit(self.path))
        footer_row.addWidget(self.btn_cancel)

        self.btn_open_folder = QPushButton("Open Folder")
        self.btn_open_folder.setFont(get_font(8, bold=True))
        self.btn_open_folder.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_open_folder.setIcon(get_svg_icon("folder_open", normal_color=ThemeColors.PRIMARY, size=12))
        self.btn_open_folder.setStyleSheet(f"""
            QPushButton {{
                background-color: {ThemeColors.PRIMARY_SUBTLE};
                color: {ThemeColors.PRIMARY_LIGHT};
                border: 1px solid {ThemeColors.PRIMARY};
                border-radius: {ThemeMetrics.RADIUS_SM};
                padding: 4px 10px;
            }}
            QPushButton:hover {{
                background-color: {ThemeColors.PRIMARY};
                color: #FFFFFF;
            }}
        """)
        self.btn_open_folder.clicked.connect(self._on_open_folder)
        footer_row.addWidget(self.btn_open_folder)

        self.btn_retry = QPushButton("Retry")
        self.btn_retry.setFont(get_font(8, bold=True))
        self.btn_retry.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_retry.setIcon(get_svg_icon("refresh", normal_color="#FFFFFF", size=12))
        self.btn_retry.setStyleSheet(f"""
            QPushButton {{
                background-color: {ThemeColors.PRIMARY};
                color: #FFFFFF;
                border: none;
                border-radius: {ThemeMetrics.RADIUS_SM};
                padding: 4px 10px;
            }}
            QPushButton:hover {{
                background-color: {ThemeColors.PRIMARY_HOVER};
            }}
        """)
        self.btn_retry.clicked.connect(lambda: self.retry_clicked.emit(self.path))
        footer_row.addWidget(self.btn_retry)

        self.btn_dismiss = QPushButton("Dismiss")
        self.btn_dismiss.setFont(get_font(8))
        self.btn_dismiss.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_dismiss.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {ThemeColors.TEXT_MUTED};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_SM};
                padding: 4px 8px;
            }}
            QPushButton:hover {{
                background-color: {ThemeColors.SURFACE_ELEVATED};
                color: {ThemeColors.TEXT_PRIMARY};
            }}
        """)
        self.btn_dismiss.clicked.connect(lambda: self.dismiss_clicked.emit(self.path))
        footer_row.addWidget(self.btn_dismiss)

        layout.addLayout(footer_row)

    def update_data(
        self,
        current_bytes: int,
        total_bytes: int,
        status: TransferStatus,
        speed_bps: float = 0.0,
        eta_seconds: Optional[float] = None,
        error_message: str = "",
        final_path: str = "",
    ):
        if status == TransferStatus.COMPLETED and total_bytes > 0:
            current_bytes = total_bytes
        self.current_bytes = current_bytes
        self.total_bytes = total_bytes
        self.status = status
        self.speed_bps = speed_bps
        self.eta_seconds = eta_seconds
        self.error_message = error_message
        if final_path:
            self.final_path = final_path

        # Direction / Peer string
        dir_str = "Download" if self.direction == "download" else "Upload"
        if self.peer:
            peer_str = f"from {self.peer}" if self.direction == "download" else f"to {self.peer}"
            self.meta_lbl.setText(f"{dir_str} • {peer_str}")
        else:
            self.meta_lbl.setText(dir_str)

        # Progress calculation
        pct = 0.0
        if total_bytes > 0:
            pct = min(100.0, (current_bytes / total_bytes) * 100.0)
        elif status == TransferStatus.COMPLETED:
            pct = 100.0

        bar_val = int(pct * 100)
        self.progress_bar.setValue(bar_val)
        self.pct_lbl.setText(f"{int(pct)}%")

        # Bytes label
        curr_fmt = convert_size(current_bytes)
        total_fmt = convert_size(total_bytes) if total_bytes > 0 else "--"
        if status == TransferStatus.COMPLETED:
            self.size_lbl.setText(curr_fmt)
        else:
            self.size_lbl.setText(f"{curr_fmt} / {total_fmt}")

        # Status badge styling and action buttons visibility
        st_name = status.name if hasattr(status, "name") else str(status)

        # Reset button visibility
        self.btn_pause.hide()
        self.btn_resume.hide()
        self.btn_cancel.hide()
        self.btn_open_folder.hide()
        self.btn_retry.hide()
        self.btn_dismiss.hide()

        if status == TransferStatus.DOWNLOADING or status == TransferStatus.NEVER_STARTED:
            self.dir_dot.setStyleSheet(f"color: {ThemeColors.PRIMARY};")
            self._set_pill_style("DOWNLOADING", ThemeColors.PRIMARY, ThemeColors.PRIMARY_SUBTLE)
            self._set_progress_bar_color(ThemeColors.PRIMARY)

            speed_str = format_transfer_speed(speed_bps)
            eta_str = format_transfer_eta(eta_seconds)
            stats_text = f"↓ {speed_str}" if speed_bps > 0 else "--"
            if eta_seconds and eta_seconds > 0:
                stats_text += f" • {eta_str}"
            self.stats_lbl.setText(stats_text)

            self.btn_pause.show()
            self.btn_cancel.show()

        elif status == TransferStatus.PAUSED:
            self.dir_dot.setStyleSheet(f"color: {ThemeColors.WARNING};")
            self._set_pill_style("PAUSED", ThemeColors.WARNING, "rgba(245, 158, 11, 0.15)")
            self._set_progress_bar_color(ThemeColors.WARNING)
            self.stats_lbl.setText("Paused")

            self.btn_resume.show()
            self.btn_cancel.show()

        elif status == TransferStatus.COMPLETED:
            self.dir_dot.setStyleSheet(f"color: {ThemeColors.SUCCESS};")
            self._set_pill_style("COMPLETED", ThemeColors.SUCCESS, "rgba(16, 185, 129, 0.15)")
            self._set_progress_bar_color(ThemeColors.SUCCESS)
            self.stats_lbl.setText("✓ Completed")

            self.btn_open_folder.show()
            self.btn_dismiss.show()

        elif status == TransferStatus.FAILED:
            self.dir_dot.setStyleSheet(f"color: {ThemeColors.DANGER};")
            self._set_pill_style("FAILED", ThemeColors.DANGER, "rgba(239, 68, 68, 0.15)")
            self._set_progress_bar_color(ThemeColors.DANGER)
            reason = error_message if error_message else "Transfer failed"
            self.stats_lbl.setText(f"⚠ {reason}")

            self.btn_retry.show()
            self.btn_dismiss.show()

        else:  # CANCELLED or other
            self.dir_dot.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED};")
            self._set_pill_style(st_name, ThemeColors.TEXT_MUTED, ThemeColors.SURFACE_ELEVATED)
            self._set_progress_bar_color(ThemeColors.TEXT_MUTED)
            self.stats_lbl.setText("Cancelled")
            self.btn_dismiss.show()

    def _set_pill_style(self, text: str, text_color: str, bg_color: str):
        self.status_pill.setText(text)
        self.status_pill.setStyleSheet(f"""
            background-color: {bg_color};
            color: {text_color};
            border: 1px solid {text_color};
            border-radius: {ThemeMetrics.RADIUS_SM};
            padding: 3px 8px;
        """)

    def _set_progress_bar_color(self, color: str):
        self.progress_bar.setStyleSheet(f"""
            QProgressBar {{
                background-color: {ThemeColors.SURFACE_ELEVATED};
                border: none;
                border-radius: 3px;
            }}
            QProgressBar::chunk {{
                background-color: {color};
                border-radius: 3px;
            }}
        """)

    def _on_open_folder(self):
        target = self.final_path
        if not target and isinstance(self.path, Path):
            target = str(self.path.parent)
        self.open_folder_clicked.emit(target or "")


class TransfersPage(BasePage):
    """Transfers Center page displaying active, completed, and paused transfers with real-time controls."""

    pause_requested = pyqtSignal(object)
    resume_requested = pyqtSignal(object)
    cancel_requested = pyqtSignal(object)
    open_folder_requested = pyqtSignal(str)
    retry_requested = pyqtSignal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        # Store transfers metadata and history
        # Key: Path or string path
        self.transfers_data: Dict[str, Dict[str, Any]] = {}
        self.cards_map: Dict[str, TransferCard] = {}

        # Speed tracking metrics: path -> {"last_bytes": int, "last_time": float, "speed_bps": float}
        self.speed_trackers: Dict[str, Dict[str, Any]] = {}

        self.current_filter = "All"
        self._build_page()

    def _build_page(self):
        # 1. Top Summary KPI Row
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)

        # Active Card
        self.card_active = self._create_kpi_card("Active", "0", "0 streams transferring", "transfers", ThemeColors.PRIMARY)
        kpi_row.addWidget(self.card_active)

        # Downloaded Card
        self.card_downloaded = self._create_kpi_card("Downloaded", "--", "0 completed", "download", ThemeColors.SUCCESS)
        kpi_row.addWidget(self.card_downloaded)

        # Uploaded Card
        self.card_uploaded = self._create_kpi_card("Uploaded", "--", "0 completed", "upload", ThemeColors.INFO)
        kpi_row.addWidget(self.card_uploaded)

        self.content_layout.addLayout(kpi_row)

        # 2. Filter Tabs Row
        tabs_row = QHBoxLayout()
        tabs_row.setSpacing(8)

        self.tab_buttons: Dict[str, QPushButton] = {}
        self.tab_group = QButtonGroup(self)
        self.tab_group.setExclusive(True)

        filter_names = ["All", "Downloads", "Uploads", "Active", "Completed", "Failed"]
        for idx, name in enumerate(filter_names):
            btn = QPushButton(f"{name} (0)")
            btn.setCheckable(True)
            btn.setFont(get_font(9, bold=True))
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {ThemeColors.SURFACE_ELEVATED};
                    color: {ThemeColors.TEXT_SECONDARY};
                    border: 1px solid {ThemeColors.BORDER};
                    border-radius: {ThemeMetrics.RADIUS_SM};
                    padding: 6px 14px;
                }}
                QPushButton:hover {{
                    color: {ThemeColors.TEXT_PRIMARY};
                    border-color: {ThemeColors.BORDER_LIGHT};
                }}
                QPushButton:checked {{
                    background-color: {ThemeColors.PRIMARY_SUBTLE};
                    color: {ThemeColors.PRIMARY_LIGHT};
                    border-color: {ThemeColors.PRIMARY};
                }}
            """)
            if idx == 0:
                btn.setChecked(True)

            btn.clicked.connect(lambda checked, n=name: self._on_filter_changed(n))
            self.tab_group.addButton(btn, idx)
            self.tab_buttons[name] = btn
            tabs_row.addWidget(btn)

        tabs_row.addStretch()
        self.content_layout.addLayout(tabs_row)

        # 3. Transfer Stream List Container
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setStyleSheet(f"""
            QScrollArea {{
                background-color: transparent;
                border: none;
            }}
            QScrollBar:vertical {{
                background-color: {ThemeColors.SURFACE};
                width: 8px;
                margin: 0px;
                border-radius: 4px;
            }}
            QScrollBar::handle:vertical {{
                background-color: {ThemeColors.SURFACE_HOVER};
                border-radius: 4px;
                min-height: 20px;
            }}
            QScrollBar::handle:vertical:hover {{
                background-color: {ThemeColors.PRIMARY};
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}
        """)

        self.list_container = QWidget()
        self.list_container.setStyleSheet("background-color: transparent;")
        self.cards_layout = QVBoxLayout(self.list_container)
        self.cards_layout.setContentsMargins(0, 4, 0, 10)
        self.cards_layout.setSpacing(10)
        self.cards_layout.setAlignment(Qt.AlignTop)

        # Empty State Box
        self.empty_box = QWidget()
        self.empty_layout = QVBoxLayout(self.empty_box)
        self.empty_layout.setContentsMargins(0, 50, 0, 50)
        self.empty_layout.setSpacing(12)
        self.empty_layout.setAlignment(Qt.AlignCenter)

        self.empty_icon = QLabel()
        self.empty_icon.setPixmap(get_svg_pixmap("transfers", color=ThemeColors.TEXT_MUTED, size=52))
        self.empty_icon.setAlignment(Qt.AlignCenter)
        self.empty_layout.addWidget(self.empty_icon)

        self.empty_title = QLabel("No transfers yet")
        self.empty_title.setFont(get_font(12, bold=True))
        self.empty_title.setStyleSheet(f"color: {ThemeColors.TEXT_SECONDARY};")
        self.empty_title.setAlignment(Qt.AlignCenter)
        self.empty_layout.addWidget(self.empty_title)

        self.empty_sub = QLabel("Files you download or direct transfer will appear here.")
        self.empty_sub.setFont(get_font(9))
        self.empty_sub.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED};")
        self.empty_sub.setAlignment(Qt.AlignCenter)
        self.empty_layout.addWidget(self.empty_sub)

        self.cards_layout.addWidget(self.empty_box)

        self.scroll_area.setWidget(self.list_container)
        self.content_layout.addWidget(self.scroll_area, stretch=1)

    def _create_kpi_card(self, title: str, val: str, sub: str, icon_name: str, accent_color: str) -> QFrame:
        card = QFrame()
        card.setObjectName("TransferKPICard")
        card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        card.setStyleSheet(f"""
            QFrame#TransferKPICard {{
                background-color: {ThemeColors.SURFACE};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_MD};
            }}
        """)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(4)

        top_h = QHBoxLayout()
        lbl_t = QLabel(title)
        lbl_t.setFont(get_font(9, bold=True))
        lbl_t.setStyleSheet(f"color: {ThemeColors.TEXT_SECONDARY};")
        top_h.addWidget(lbl_t)
        top_h.addStretch()

        ic = QLabel()
        ic.setPixmap(get_svg_pixmap(icon_name, color=accent_color, size=16))
        top_h.addWidget(ic)
        layout.addLayout(top_h)

        val_lbl = QLabel(val)
        val_lbl.setFont(get_font(16, bold=True))
        val_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY};")
        card.val_lbl = val_lbl
        layout.addWidget(val_lbl)

        sub_lbl = QLabel(sub)
        sub_lbl.setFont(get_font(8))
        sub_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED};")
        card.sub_lbl = sub_lbl
        layout.addWidget(sub_lbl)

        return card

    def _on_filter_changed(self, filter_name: str):
        self.current_filter = filter_name
        self._apply_filter()

    def _get_item_key(self, path: Any) -> str:
        return str(path)

    def add_or_update_transfer(
        self,
        path: Any,
        name: str = "",
        direction: str = "download",
        peer: str = "",
        current_bytes: int = 0,
        total_bytes: int = 0,
        status: TransferStatus = TransferStatus.DOWNLOADING,
        error_message: str = "",
        final_path: str = "",
    ):
        """Adds a new transfer item or updates an existing card in place."""
        key = self._get_item_key(path)
        existing = self.transfers_data.get(key, {})

        if not name:
            name = existing.get("name") or (Path(path).name if isinstance(path, (str, Path)) else "Transfer")
        if not peer and existing.get("peer"):
            peer = existing.get("peer")
        if total_bytes <= 0 and existing.get("total_bytes", 0) > 0:
            total_bytes = existing.get("total_bytes", 0)
        if not final_path and existing.get("final_path"):
            final_path = existing.get("final_path")
        if not direction and existing.get("direction"):
            direction = existing.get("direction", "download")

        if status == TransferStatus.COMPLETED:
            if total_bytes > 0:
                current_bytes = total_bytes
            elif current_bytes <= 0 and existing.get("current_bytes", 0) > 0:
                current_bytes = existing.get("current_bytes", 0)
        else:
            if current_bytes <= 0 and existing.get("current_bytes", 0) > 0:
                current_bytes = existing.get("current_bytes", 0)

        # Calculate speed & ETA
        now = time.time()
        speed_bps = 0.0
        eta_seconds = None

        if status in [TransferStatus.DOWNLOADING, TransferStatus.NEVER_STARTED]:
            if key in self.speed_trackers:
                tracker = self.speed_trackers[key]
                dt = now - tracker["last_time"]
                if dt >= 0.15:  # update speed every 150ms+
                    db = current_bytes - tracker["last_bytes"]
                    if db >= 0:
                        instant_speed = db / dt
                        # Exponential smoothing
                        speed_bps = 0.7 * instant_speed + 0.3 * tracker.get("speed_bps", instant_speed)
                    tracker["last_bytes"] = current_bytes
                    tracker["last_time"] = now
                    tracker["speed_bps"] = speed_bps
                else:
                    speed_bps = tracker.get("speed_bps", 0.0)
            else:
                self.speed_trackers[key] = {
                    "last_bytes": current_bytes,
                    "last_time": now,
                    "speed_bps": 0.0,
                }

            if speed_bps > 0 and total_bytes > current_bytes:
                eta_seconds = (total_bytes - current_bytes) / speed_bps
        else:
            self.speed_trackers.pop(key, None)

        # Store data
        self.transfers_data[key] = {
            "path": path,
            "name": name,
            "direction": direction,
            "peer": peer,
            "current_bytes": current_bytes,
            "total_bytes": total_bytes,
            "status": status,
            "speed_bps": speed_bps,
            "eta_seconds": eta_seconds,
            "error_message": error_message,
            "final_path": final_path,
        }

        # Create or update card
        if key not in self.cards_map:
            card = TransferCard(
                path=path,
                name=name,
                direction=direction,
                peer=peer,
                current_bytes=current_bytes,
                total_bytes=total_bytes,
                status=status,
                speed_bps=speed_bps,
                eta_seconds=eta_seconds,
                error_message=error_message,
                final_path=final_path,
                parent=self.list_container,
            )
            card.pause_clicked.connect(self.pause_requested.emit)
            card.resume_clicked.connect(self.resume_requested.emit)
            card.cancel_clicked.connect(self.cancel_requested.emit)
            card.open_folder_clicked.connect(self.open_folder_requested.emit)
            card.retry_clicked.connect(self.retry_requested.emit)
            card.dismiss_clicked.connect(self.remove_transfer)

            self.cards_map[key] = card
            # Insert at top (index 0) above other cards and empty state
            self.cards_layout.insertWidget(0, card)
        else:
            self.cards_map[key].update_data(
                current_bytes=current_bytes,
                total_bytes=total_bytes,
                status=status,
                speed_bps=speed_bps,
                eta_seconds=eta_seconds,
                error_message=error_message,
                final_path=final_path,
            )

        self._refresh_kpis_and_tabs()
        self._apply_filter()

    def remove_transfer(self, path: Any):
        """Removes a transfer card and item from the view."""
        key = self._get_item_key(path)
        if key in self.cards_map:
            card = self.cards_map.pop(key)
            self.cards_layout.removeWidget(card)
            card.deleteLater()

        self.transfers_data.pop(key, None)
        self.speed_trackers.pop(key, None)

        self._refresh_kpis_and_tabs()
        self._apply_filter()

    def _refresh_kpis_and_tabs(self):
        """Calculates tab counts and top summary KPI metrics."""
        counts = {
            "All": len(self.transfers_data),
            "Downloads": 0,
            "Uploads": 0,
            "Active": 0,
            "Completed": 0,
            "Failed": 0,
        }

        total_downloaded_bytes = 0
        total_uploaded_bytes = 0
        active_count = 0
        completed_downloads_count = 0
        completed_uploads_count = 0

        for item in self.transfers_data.values():
            direction = item.get("direction", "download")
            status = item.get("status")
            curr_b = item.get("current_bytes", 0)
            tot_b = item.get("total_bytes", curr_b)

            if direction == "download":
                counts["Downloads"] += 1
            elif direction == "upload":
                counts["Uploads"] += 1

            if status in [TransferStatus.DOWNLOADING, TransferStatus.PAUSED, TransferStatus.NEVER_STARTED]:
                counts["Active"] += 1
                active_count += 1
            elif status == TransferStatus.COMPLETED:
                counts["Completed"] += 1
                if direction == "download":
                    total_downloaded_bytes += tot_b or curr_b
                    completed_downloads_count += 1
                else:
                    total_uploaded_bytes += tot_b or curr_b
                    completed_uploads_count += 1
            elif status == TransferStatus.FAILED:
                counts["Failed"] += 1

        # Update tab buttons
        for name, btn in self.tab_buttons.items():
            btn.setText(f"{name} ({counts.get(name, 0)})")

        # Update KPI cards
        self.card_active.val_lbl.setText(f"{active_count}")
        self.card_active.sub_lbl.setText(f"{active_count} stream(s) transferring")

        if total_downloaded_bytes > 0:
            self.card_downloaded.val_lbl.setText(convert_size(total_downloaded_bytes))
        else:
            self.card_downloaded.val_lbl.setText("--")
        self.card_downloaded.sub_lbl.setText(f"{completed_downloads_count} completed downloads")

        if total_uploaded_bytes > 0:
            self.card_uploaded.val_lbl.setText(convert_size(total_uploaded_bytes))
        else:
            self.card_uploaded.val_lbl.setText("--")
        self.card_uploaded.sub_lbl.setText(f"{completed_uploads_count} completed uploads")

    def _apply_filter(self):
        """Shows or hides transfer cards based on current filter."""
        visible_count = 0

        for key, card in self.cards_map.items():
            item = self.transfers_data.get(key, {})
            direction = item.get("direction", "download")
            status = item.get("status")

            show = False
            if self.current_filter == "All":
                show = True
            elif self.current_filter == "Downloads" and direction == "download":
                show = True
            elif self.current_filter == "Uploads" and direction == "upload":
                show = True
            elif self.current_filter == "Active" and status in [
                TransferStatus.DOWNLOADING,
                TransferStatus.PAUSED,
                TransferStatus.NEVER_STARTED,
            ]:
                show = True
            elif self.current_filter == "Completed" and status == TransferStatus.COMPLETED:
                show = True
            elif self.current_filter == "Failed" and status == TransferStatus.FAILED:
                show = True

            card.setVisible(show)
            if show:
                visible_count += 1

        # Update empty state
        if visible_count == 0:
            self.empty_box.show()
            self._update_empty_state_text()
        else:
            self.empty_box.hide()

    def _update_empty_state_text(self):
        filter_messages = {
            "All": ("No transfers yet", "Files you download or share across peers will appear here."),
            "Downloads": ("No downloads", "You have not started any file or folder downloads yet."),
            "Uploads": ("No uploads", "No direct file uploads or shares sent to peers yet."),
            "Active": ("No active transfers", "All transfers are currently idle or finished."),
            "Completed": ("No completed transfers yet", "Finished downloads will be listed here with quick folder access."),
            "Failed": ("No failed transfers", "Any interrupted or failed transfers will appear here for retry."),
        }
        title, sub = filter_messages.get(self.current_filter, ("No transfers", ""))
        self.empty_title.setText(title)
        self.empty_sub.setText(sub)


