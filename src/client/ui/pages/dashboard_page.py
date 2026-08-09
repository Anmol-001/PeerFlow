"""Dashboard Page for PeerFlow.

Displays real-time network overview, live active peer status, local shared files summary,
active download/upload stream progress, and recent activity log.
"""

import time
from datetime import datetime
from pathlib import Path
from typing import Any

from PyQt5.QtCore import QSize, Qt, pyqtSignal
from PyQt5.QtGui import QIcon, QPixmap
from PyQt5.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ui.icons import get_svg_pixmap
from ui.pages.base_page import BasePage
from ui.theme import ThemeColors, ThemeMetrics, get_font
from utils.constants import ONLINE_TIMEOUT
from utils.types import ProgressBarData, TransferProgress, TransferStatus


def format_bytes(num_bytes: int | float | None) -> str:
    """Safely formats byte integers to human readable sizes (KB, MB, GB)."""
    if num_bytes is None:
        return "—"
    try:
        n = float(num_bytes)
        for unit in ["B", "KB", "MB", "GB", "TB"]:
            if abs(n) < 1024.0 or unit == "TB":
                if unit == "B":
                    return f"{int(n)} B"
                return f"{n:.1f} {unit}"
            n /= 1024.0
        return f"{n:.1f} PB"
    except Exception:
        return "—"


def format_event_time(timestamp: float) -> str:
    """Formats epoch seconds into relative time string (e.g. 'Just now', '2m ago')."""
    diff = max(0, int(time.time() - timestamp))
    if diff < 10:
        return "Just now"
    if diff < 60:
        return f"{diff}s ago"
    if diff < 3600:
        return f"{diff // 60}m ago"
    if diff < 86400:
        return f"{diff // 3600}h ago"
    return datetime.fromtimestamp(timestamp).strftime("%b %d, %H:%M")


class StatCard(QFrame):
    """Modern elevated metric/KPI card with icon, dynamic metric, and subtitle."""

    def __init__(self, title: str, value: str, subtitle: str, icon_name: str, accent_color: str = None, parent=None):
        super().__init__(parent)
        self.setObjectName("StatCard")
        self.accent_color = accent_color or ThemeColors.PRIMARY

        self.setStyleSheet(f"""
            QFrame#StatCard {{
                background-color: {ThemeColors.SURFACE_ELEVATED};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_MD};
            }}
            QFrame#StatCard:hover {{
                border: 1px solid {ThemeColors.BORDER_LIGHT};
                background-color: {ThemeColors.SURFACE_HOVER};
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(8)

        # Header row: Title + Icon Badge
        top_row = QHBoxLayout()
        top_row.setSpacing(8)

        self.lbl_title = QLabel(title.upper())
        self.lbl_title.setFont(get_font(8, bold=True))
        self.lbl_title.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED}; letter-spacing: 0.8px;")
        top_row.addWidget(self.lbl_title)
        top_row.addStretch()

        self.icon_badge = QLabel()
        self.icon_badge.setFixedSize(30, 30)
        self.icon_badge.setAlignment(Qt.AlignCenter)
        self.icon_badge.setPixmap(get_svg_pixmap(icon_name, color=self.accent_color, size=16))
        self.icon_badge.setStyleSheet(f"""
            background-color: {ThemeColors.SURFACE};
            border: 1px solid {ThemeColors.BORDER};
            border-radius: 6px;
        """)
        top_row.addWidget(self.icon_badge)
        layout.addLayout(top_row)

        # Value label
        self.lbl_val = QLabel(value)
        self.lbl_val.setFont(get_font(17, bold=True))
        self.lbl_val.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY}; font-weight: 700;")
        layout.addWidget(self.lbl_val)

        # Subtitle
        self.lbl_sub = QLabel(subtitle)
        self.lbl_sub.setFont(get_font(8))
        self.lbl_sub.setStyleSheet(f"color: {ThemeColors.TEXT_SECONDARY};")
        layout.addWidget(self.lbl_sub)

    def set_value(self, val: str):
        self.lbl_val.setText(val)

    def set_subtitle(self, sub: str):
        self.lbl_sub.setText(sub)


class ActiveTransferItem(QFrame):
    """Widget displaying a single active or recent transfer stream."""

    def __init__(self, filename: str, progress: int, total: int, status: TransferStatus, direction: str = "download", parent=None):
        super().__init__(parent)
        self.setObjectName("ActiveTransferItem")
        self.setStyleSheet(f"""
            QFrame#ActiveTransferItem {{
                background-color: {ThemeColors.SURFACE_ELEVATED};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_SM};
            }}
            QFrame#ActiveTransferItem:hover {{
                border-color: {ThemeColors.BORDER_LIGHT};
            }}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        # Top row: icon + name + badge
        top_row = QHBoxLayout()
        top_row.setSpacing(10)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_svg_pixmap("transfers", color=ThemeColors.PRIMARY, size=16))
        top_row.addWidget(icon_lbl)

        name_lbl = QLabel(filename)
        name_lbl.setFont(get_font(10, bold=True))
        name_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY}; font-weight: 600;")
        top_row.addWidget(name_lbl, stretch=1)

        # Status badge
        badge = QLabel()
        badge.setFont(get_font(8, bold=True))
        if status == TransferStatus.DOWNLOADING:
            badge.setText("DOWNLOADING")
            badge.setStyleSheet("background-color: #1E3A8A; color: #93C5FD; border-radius: 4px; padding: 2px 8px; font-weight: 700;")
        elif status == TransferStatus.PAUSED:
            badge.setText("PAUSED")
            badge.setStyleSheet("background-color: #78350F; color: #FDE68A; border-radius: 4px; padding: 2px 8px; font-weight: 700;")
        elif status == TransferStatus.COMPLETED:
            badge.setText("COMPLETED")
            badge.setStyleSheet("background-color: #064E3B; color: #6EE7B7; border-radius: 4px; padding: 2px 8px; font-weight: 700;")
        else:
            badge.setText("QUEUED")
            badge.setStyleSheet("background-color: #374151; color: #D1D5DB; border-radius: 4px; padding: 2px 8px; font-weight: 700;")
        top_row.addWidget(badge)
        layout.addLayout(top_row)

        # Progress bar
        percent = 0
        if total > 0:
            percent = min(100, max(0, int((progress / total) * 100)))

        prog_bar = QProgressBar()
        prog_bar.setFixedHeight(8)
        prog_bar.setTextVisible(False)
        prog_bar.setRange(0, 100)
        prog_bar.setValue(percent)
        prog_bar.setStyleSheet(f"""
            QProgressBar {{
                background-color: {ThemeColors.SURFACE};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: 4px;
            }}
            QProgressBar::chunk {{
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6366F1, stop:1 #818CF8);
                border-radius: 3px;
            }}
        """)
        layout.addWidget(prog_bar)

        # Stats row
        stats_row = QHBoxLayout()
        stats_lbl = QLabel(f"{format_bytes(progress)} / {format_bytes(total)} ({percent}%)")
        stats_lbl.setFont(get_font(8))
        stats_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_SECONDARY};")
        stats_row.addWidget(stats_lbl)
        stats_row.addStretch()

        dir_lbl = QLabel("↓ Download" if direction == "download" else "↑ Upload")
        dir_lbl.setFont(get_font(8, bold=True))
        dir_lbl.setStyleSheet(f"color: {ThemeColors.INFO};")
        stats_row.addWidget(dir_lbl)
        layout.addLayout(stats_row)


class OnlinePeerItem(QFrame):
    """Widget displaying a single online peer in the preview section."""

    def __init__(self, username: str, last_seen_ts: float, parent=None):
        super().__init__(parent)
        self.setObjectName("OnlinePeerItem")
        self.setStyleSheet(f"""
            QFrame#OnlinePeerItem {{
                background-color: {ThemeColors.SURFACE_ELEVATED};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_SM};
            }}
            QFrame#OnlinePeerItem:hover {{
                border-color: {ThemeColors.BORDER_LIGHT};
                background-color: {ThemeColors.SURFACE_HOVER};
            }}
        """)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(12)

        # Avatar circle
        initial = username[0].upper() if username else "P"
        avatar = QLabel(initial)
        avatar.setFixedSize(34, 34)
        avatar.setAlignment(Qt.AlignCenter)
        avatar.setFont(get_font(11, bold=True))
        avatar.setStyleSheet(f"""
            background-color: #2D3342;
            color: {ThemeColors.PRIMARY_LIGHT};
            border: 1px solid {ThemeColors.BORDER};
            border-radius: 17px;
            font-weight: 700;
        """)
        layout.addWidget(avatar)

        # Info
        info_col = QVBoxLayout()
        info_col.setContentsMargins(0, 0, 0, 0)
        info_col.setSpacing(3)

        name_lbl = QLabel(username)
        name_lbl.setFont(get_font(10, bold=True))
        name_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY}; font-weight: 600;")
        info_col.addWidget(name_lbl)

        is_online = (time.time() - last_seen_ts) <= ONLINE_TIMEOUT
        sub_text = "🟢 Active now" if is_online else f"Last seen: {format_event_time(last_seen_ts)}"
        status_sub = QLabel(sub_text)
        status_sub.setFont(get_font(8))
        status_sub.setStyleSheet(f"color: {ThemeColors.SUCCESS if is_online else ThemeColors.TEXT_MUTED};")
        info_col.addWidget(status_sub)
        layout.addLayout(info_col, stretch=1)


class ActivityLogItem(QFrame):
    """Widget displaying a single activity event item."""

    def __init__(self, title: str, description: str, timestamp_str: str, icon_name: str = "brand", parent=None):
        super().__init__(parent)
        self.setObjectName("ActivityLogItem")
        self.setStyleSheet(f"""
            QFrame#ActivityLogItem {{
                background-color: {ThemeColors.SURFACE_ELEVATED};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_SM};
            }}
            QFrame#ActivityLogItem:hover {{
                border-color: {ThemeColors.BORDER_LIGHT};
            }}
        """)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(12)

        icon_badge = QLabel()
        icon_badge.setFixedSize(28, 28)
        icon_badge.setAlignment(Qt.AlignCenter)
        icon_badge.setPixmap(get_svg_pixmap(icon_name, color=ThemeColors.PRIMARY, size=15))
        icon_badge.setStyleSheet(f"""
            background-color: {ThemeColors.SURFACE};
            border: 1px solid {ThemeColors.BORDER};
            border-radius: 6px;
        """)
        layout.addWidget(icon_badge)

        info_col = QVBoxLayout()
        info_col.setContentsMargins(0, 0, 0, 0)
        info_col.setSpacing(2)

        t_lbl = QLabel(title)
        t_lbl.setFont(get_font(9, bold=True))
        t_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY}; font-weight: 600;")
        info_col.addWidget(t_lbl)

        if description:
            d_lbl = QLabel(description)
            d_lbl.setFont(get_font(8))
            d_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_SECONDARY};")
            info_col.addWidget(d_lbl)
        layout.addLayout(info_col, stretch=1)

        time_lbl = QLabel(timestamp_str)
        time_lbl.setFont(get_font(8))
        time_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED}; background: {ThemeColors.SURFACE}; border: 1px solid {ThemeColors.BORDER}; border-radius: 4px; padding: 2px 6px;")
        layout.addWidget(time_lbl)


class DashboardPage(BasePage):
    """Production Dashboard Page for PeerFlow.

    Connects to real application state: live peers, shared files,
    active transfers, connection status, and event activity.
    """

    navigate_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.username = "User"
        self.server_ip = ""
        self.is_connected = False
        self._activities = []

        self._build_page()

    def _build_page(self):
        """Constructs the full production dashboard layout."""
        main_layout = self.content_layout
        main_layout.setSpacing(22)

        # -------------------------------------------------------------
        # 1. Welcome & Status Banner
        # -------------------------------------------------------------
        self.banner = QFrame()
        self.banner.setObjectName("DashboardBanner")
        self.banner.setStyleSheet(f"""
            QFrame#DashboardBanner {{
                background-color: {ThemeColors.SURFACE};
                border: 1px solid {ThemeColors.BORDER};
                border-left: 4px solid {ThemeColors.PRIMARY};
                border-radius: {ThemeMetrics.RADIUS_MD};
            }}
        """)
        banner_layout = QHBoxLayout(self.banner)
        banner_layout.setContentsMargins(20, 16, 20, 16)
        banner_layout.setSpacing(16)

        welcome_col = QVBoxLayout()
        welcome_col.setContentsMargins(0, 0, 0, 0)
        welcome_col.setSpacing(4)

        self.lbl_welcome = QLabel("Welcome back, User 👋")
        self.lbl_welcome.setFont(get_font(14, bold=True))
        self.lbl_welcome.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY}; font-weight: 700;")
        welcome_col.addWidget(self.lbl_welcome)

        self.lbl_welcome_sub = QLabel("Here's what's happening across your PeerFlow network.")
        self.lbl_welcome_sub.setFont(get_font(9))
        self.lbl_welcome_sub.setStyleSheet(f"color: {ThemeColors.TEXT_SECONDARY};")
        welcome_col.addWidget(self.lbl_welcome_sub)
        banner_layout.addLayout(welcome_col, stretch=1)

        # Connection status pill
        self.pill_connection = QLabel("🔴 Offline")
        self.pill_connection.setFont(get_font(9, bold=True))
        self.pill_connection.setStyleSheet(f"""
            background-color: #2D1D1D;
            color: #F87171;
            border: 1px solid #7F1D1D;
            border-radius: 12px;
            padding: 6px 14px;
        """)
        banner_layout.addWidget(self.pill_connection)
        main_layout.addWidget(self.banner)

        # -------------------------------------------------------------
        # 2. Metric / KPI Stat Cards Row (4 cards)
        # -------------------------------------------------------------
        self.stats_grid = QGridLayout()
        self.stats_grid.setHorizontalSpacing(16)
        self.stats_grid.setVerticalSpacing(16)

        self.card_peers = StatCard(
            title="Online Peers",
            value="0 Online",
            subtitle="Searching for swarm...",
            icon_name="network",
            accent_color=ThemeColors.PRIMARY,
        )
        self.card_shared = StatCard(
            title="Shared Files",
            value="0 Files (0 B)",
            subtitle="Local share directory",
            icon_name="folder",
            accent_color="#38BDF8",
        )
        self.card_transfers = StatCard(
            title="Active Transfers",
            value="0 Active",
            subtitle="No downloads or uploads",
            icon_name="transfers",
            accent_color="#F59E0B",
        )
        self.card_activity = StatCard(
            title="Network Activity",
            value="Idle",
            subtitle="Bandwidth: —",
            icon_name="brand",
            accent_color="#22C55E",
        )

        self.stats_grid.addWidget(self.card_peers, 0, 0)
        self.stats_grid.addWidget(self.card_shared, 0, 1)
        self.stats_grid.addWidget(self.card_transfers, 0, 2)
        self.stats_grid.addWidget(self.card_activity, 0, 3)
        main_layout.addLayout(self.stats_grid)

        # -------------------------------------------------------------
        # 3. Quick Actions Toolbar Card
        # -------------------------------------------------------------
        self.quick_actions_card = QFrame()
        self.quick_actions_card.setObjectName("QuickActionsCard")
        self.quick_actions_card.setStyleSheet(f"""
            QFrame#QuickActionsCard {{
                background-color: {ThemeColors.SURFACE};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_MD};
            }}
        """)
        qa_layout = QVBoxLayout(self.quick_actions_card)
        qa_layout.setContentsMargins(20, 16, 20, 16)
        qa_layout.setSpacing(12)

        qa_header = QHBoxLayout()
        qa_icon = QLabel()
        qa_icon.setPixmap(get_svg_pixmap("brand", color=ThemeColors.PRIMARY, size=18))
        qa_header.addWidget(qa_icon)

        qa_col = QVBoxLayout()
        qa_col.setContentsMargins(0, 0, 0, 0)
        qa_col.setSpacing(2)
        qa_title = QLabel("Quick Actions")
        qa_title.setFont(get_font(10, bold=True))
        qa_title.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY}; font-weight: 600;")
        qa_col.addWidget(qa_title)
        qa_sub = QLabel("Shortcuts for frequent peer-to-peer operations")
        qa_sub.setFont(get_font(8))
        qa_sub.setStyleSheet(f"color: {ThemeColors.TEXT_SECONDARY};")
        qa_col.addWidget(qa_sub)
        qa_header.addLayout(qa_col, stretch=1)
        qa_layout.addLayout(qa_header)

        # Buttons row
        buttons_row = QHBoxLayout()
        buttons_row.setSpacing(12)

        btn_search = QPushButton("  Search Files")
        btn_search.setIcon(QIcon(get_svg_pixmap("search", color=ThemeColors.TEXT_PRIMARY, size=16)))
        btn_search.setFont(get_font(9, bold=True))
        btn_search.setCursor(Qt.PointingHandCursor)
        btn_search.setStyleSheet(self._action_button_style())
        btn_search.clicked.connect(lambda: self.navigate_requested.emit("search"))
        buttons_row.addWidget(btn_search)

        btn_transfers = QPushButton("  Open Transfers")
        btn_transfers.setIcon(QIcon(get_svg_pixmap("transfers", color=ThemeColors.TEXT_PRIMARY, size=16)))
        btn_transfers.setFont(get_font(9, bold=True))
        btn_transfers.setCursor(Qt.PointingHandCursor)
        btn_transfers.setStyleSheet(self._action_button_style())
        btn_transfers.clicked.connect(lambda: self.navigate_requested.emit("transfers"))
        buttons_row.addWidget(btn_transfers)

        btn_messages = QPushButton("  Open Messages")
        btn_messages.setIcon(QIcon(get_svg_pixmap("messages", color=ThemeColors.TEXT_PRIMARY, size=16)))
        btn_messages.setFont(get_font(9, bold=True))
        btn_messages.setCursor(Qt.PointingHandCursor)
        btn_messages.setStyleSheet(self._action_button_style())
        btn_messages.clicked.connect(lambda: self.navigate_requested.emit("messages"))
        buttons_row.addWidget(btn_messages)

        btn_network = QPushButton("  View Network")
        btn_network.setIcon(QIcon(get_svg_pixmap("network", color=ThemeColors.TEXT_PRIMARY, size=16)))
        btn_network.setFont(get_font(9, bold=True))
        btn_network.setCursor(Qt.PointingHandCursor)
        btn_network.setStyleSheet(self._action_button_style())
        btn_network.clicked.connect(lambda: self.navigate_requested.emit("network"))
        buttons_row.addWidget(btn_network)

        qa_layout.addLayout(buttons_row)
        main_layout.addWidget(self.quick_actions_card)

        # -------------------------------------------------------------
        # 4. Two-Column Dashboard Content (Transfers & Activity / Online Peers)
        # -------------------------------------------------------------
        content_grid = QGridLayout()
        content_grid.setHorizontalSpacing(18)
        content_grid.setVerticalSpacing(18)

        # Left Column Container: Active Transfers + Activity Feed
        left_col = QVBoxLayout()
        left_col.setContentsMargins(0, 0, 0, 0)
        left_col.setSpacing(18)

        # --- Card: Active Transfers ---
        self.transfers_card = QFrame()
        self.transfers_card.setObjectName("DashboardSectionCard")
        self.transfers_card.setStyleSheet(f"""
            QFrame#DashboardSectionCard {{
                background-color: {ThemeColors.SURFACE};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_MD};
            }}
        """)
        tcard_layout = QVBoxLayout(self.transfers_card)
        tcard_layout.setContentsMargins(20, 16, 20, 16)
        tcard_layout.setSpacing(12)

        # Section Header
        th_row = QHBoxLayout()
        th_icon = QLabel()
        th_icon.setPixmap(get_svg_pixmap("transfers", color=ThemeColors.PRIMARY, size=18))
        th_row.addWidget(th_icon)

        th_info = QVBoxLayout()
        th_info.setContentsMargins(0, 0, 0, 0)
        th_info.setSpacing(2)
        th_title = QLabel("Active Transfers")
        th_title.setFont(get_font(10, bold=True))
        th_title.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY}; font-weight: 600;")
        th_info.addWidget(th_title)
        th_sub = QLabel("Real-time download and upload stream progress")
        th_sub.setFont(get_font(8))
        th_sub.setStyleSheet(f"color: {ThemeColors.TEXT_SECONDARY};")
        th_info.addWidget(th_sub)
        th_row.addLayout(th_info, stretch=1)

        btn_view_transfers = QPushButton("Open Transfers →")
        btn_view_transfers.setFont(get_font(8, bold=True))
        btn_view_transfers.setCursor(Qt.PointingHandCursor)
        btn_view_transfers.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {ThemeColors.PRIMARY};
                border: none;
                font-weight: 600;
            }}
            QPushButton:hover {{
                color: {ThemeColors.PRIMARY_LIGHT};
                text-decoration: underline;
            }}
        """)
        btn_view_transfers.clicked.connect(lambda: self.navigate_requested.emit("transfers"))
        th_row.addWidget(btn_view_transfers)
        tcard_layout.addLayout(th_row)

        # Container for transfer items
        self.transfers_list_container = QWidget()
        self.transfers_list_layout = QVBoxLayout(self.transfers_list_container)
        self.transfers_list_layout.setContentsMargins(0, 0, 0, 0)
        self.transfers_list_layout.setSpacing(8)

        self.empty_transfers_lbl = QLabel("Nothing is transferring right now.\nYour active downloads and uploads will appear here.")
        self.empty_transfers_lbl.setFont(get_font(9))
        self.empty_transfers_lbl.setAlignment(Qt.AlignCenter)
        self.empty_transfers_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED}; padding: 22px 0px; line-height: 1.4;")
        self.transfers_list_layout.addWidget(self.empty_transfers_lbl)

        tcard_layout.addWidget(self.transfers_list_container)
        left_col.addWidget(self.transfers_card)

        # --- Card: Recent Activity ---
        self.activity_card = QFrame()
        self.activity_card.setObjectName("DashboardActivityCard")
        self.activity_card.setStyleSheet(f"""
            QFrame#DashboardActivityCard {{
                background-color: {ThemeColors.SURFACE};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_MD};
            }}
        """)
        acard_layout = QVBoxLayout(self.activity_card)
        acard_layout.setContentsMargins(20, 16, 20, 16)
        acard_layout.setSpacing(12)

        # Section Header
        ah_row = QHBoxLayout()
        ah_icon = QLabel()
        ah_icon.setPixmap(get_svg_pixmap("brand", color=ThemeColors.PRIMARY, size=18))
        ah_row.addWidget(ah_icon)

        ah_info = QVBoxLayout()
        ah_info.setContentsMargins(0, 0, 0, 0)
        ah_info.setSpacing(2)
        ah_title = QLabel("Recent Activity")
        ah_title.setFont(get_font(10, bold=True))
        ah_title.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY}; font-weight: 600;")
        ah_info.addWidget(ah_title)
        ah_sub = QLabel("Real-time events, transfers and peer network updates")
        ah_sub.setFont(get_font(8))
        ah_sub.setStyleSheet(f"color: {ThemeColors.TEXT_SECONDARY};")
        ah_info.addWidget(ah_sub)
        ah_row.addLayout(ah_info, stretch=1)
        acard_layout.addLayout(ah_row)

        # Container for activity items
        self.activity_list_container = QWidget()
        self.activity_list_layout = QVBoxLayout(self.activity_list_container)
        self.activity_list_layout.setContentsMargins(0, 0, 0, 0)
        self.activity_list_layout.setSpacing(8)

        self.empty_activity_lbl = QLabel("No recent activity logged.\nEvents and notifications will appear here.")
        self.empty_activity_lbl.setFont(get_font(9))
        self.empty_activity_lbl.setAlignment(Qt.AlignCenter)
        self.empty_activity_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED}; padding: 22px 0px; line-height: 1.4;")
        self.activity_list_layout.addWidget(self.empty_activity_lbl)

        acard_layout.addWidget(self.activity_list_container)
        left_col.addWidget(self.activity_card)

        # Right Column Container: Online Peers
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(18)

        # --- Card: Online Peers ---
        self.peers_card = QFrame()
        self.peers_card.setObjectName("DashboardPeersCard")
        self.peers_card.setStyleSheet(f"""
            QFrame#DashboardPeersCard {{
                background-color: {ThemeColors.SURFACE};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_MD};
            }}
        """)
        pcard_layout = QVBoxLayout(self.peers_card)
        pcard_layout.setContentsMargins(20, 16, 20, 16)
        pcard_layout.setSpacing(12)

        # Section Header
        ph_row = QHBoxLayout()
        ph_icon = QLabel()
        ph_icon.setPixmap(get_svg_pixmap("network", color=ThemeColors.PRIMARY, size=18))
        ph_row.addWidget(ph_icon)

        ph_info = QVBoxLayout()
        ph_info.setContentsMargins(0, 0, 0, 0)
        ph_info.setSpacing(2)
        ph_title = QLabel("Online Peers")
        ph_title.setFont(get_font(10, bold=True))
        ph_title.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY}; font-weight: 600;")
        ph_info.addWidget(ph_title)
        ph_sub = QLabel("Peers currently active on network")
        ph_sub.setFont(get_font(8))
        ph_sub.setStyleSheet(f"color: {ThemeColors.TEXT_SECONDARY};")
        ph_info.addWidget(ph_sub)
        ph_row.addLayout(ph_info, stretch=1)

        btn_view_peers = QPushButton("View all peers →")
        btn_view_peers.setFont(get_font(8, bold=True))
        btn_view_peers.setCursor(Qt.PointingHandCursor)
        btn_view_peers.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {ThemeColors.PRIMARY};
                border: none;
                font-weight: 600;
            }}
            QPushButton:hover {{
                color: {ThemeColors.PRIMARY_LIGHT};
                text-decoration: underline;
            }}
        """)
        btn_view_peers.clicked.connect(lambda: self.navigate_requested.emit("network"))
        ph_row.addWidget(btn_view_peers)
        pcard_layout.addLayout(ph_row)

        # Container for peer items
        self.peers_list_container = QWidget()
        self.peers_list_layout = QVBoxLayout(self.peers_list_container)
        self.peers_list_layout.setContentsMargins(0, 0, 0, 0)
        self.peers_list_layout.setSpacing(8)

        self.empty_peers_lbl = QLabel("No peers currently online on the local network.")
        self.empty_peers_lbl.setFont(get_font(9))
        self.empty_peers_lbl.setAlignment(Qt.AlignCenter)
        self.empty_peers_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED}; padding: 22px 0px;")
        self.peers_list_layout.addWidget(self.empty_peers_lbl)

        pcard_layout.addWidget(self.peers_list_container)
        pcard_layout.addStretch()
        right_col.addWidget(self.peers_card)

        # Add both columns to grid (60% / 40% ratio)
        content_grid.addLayout(left_col, 0, 0)
        content_grid.addLayout(right_col, 0, 1)
        content_grid.setColumnStretch(0, 3)
        content_grid.setColumnStretch(1, 2)
        main_layout.addLayout(content_grid)

        # Final stretch
        main_layout.addStretch()

    def _action_button_style(self) -> str:
        """Returns stylesheet for standard quick action buttons."""
        return f"""
            QPushButton {{
                background-color: {ThemeColors.SURFACE_ELEVATED};
                color: {ThemeColors.TEXT_PRIMARY};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_SM};
                padding: 10px 16px;
                text-align: center;
            }}
            QPushButton:hover {{
                background-color: {ThemeColors.SURFACE_HOVER};
                border-color: {ThemeColors.BORDER_LIGHT};
            }}
            QPushButton:pressed {{
                background-color: {ThemeColors.SURFACE_ACTIVE};
            }}
        """

    def set_user_info(self, username: str, server_ip: str = "", is_connected: bool = False):
        """Sets the active user identity and server connection status."""
        self.username = username or "User"
        self.server_ip = server_ip
        self.is_connected = is_connected
        self.lbl_welcome.setText(f"Welcome back, {self.username} 👋")
        self.set_connection_state(is_connected, server_ip)

    def set_connection_state(self, is_connected: bool, server_ip: str = "", status_text: str = ""):
        """Updates the top banner connection pill with real server state."""
        self.is_connected = is_connected
        ip_str = f" ({server_ip})" if server_ip else ""
        if is_connected:
            self.pill_connection.setText(f"🟢 Connected{ip_str}")
            self.pill_connection.setStyleSheet(f"""
                background-color: #064E3B;
                color: #6EE7B7;
                border: 1px solid #065F46;
                border-radius: 12px;
                padding: 6px 14px;
            """)
            self.card_activity.set_subtitle("Server heartbeat active")
        else:
            txt = status_text or "Offline"
            self.pill_connection.setText(f"🔴 {txt}{ip_str}")
            self.pill_connection.setStyleSheet(f"""
                background-color: #2D1D1D;
                color: #F87171;
                border: 1px solid #7F1D1D;
                border-radius: 12px;
                padding: 6px 14px;
            """)
            self.card_activity.set_subtitle("No active server connection")

    def _clear_layout(self, layout: QVBoxLayout):
        """Safely detaches and deletes all widgets within a layout."""
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

    def update_peers_data(self, uname_to_status: dict[str, float]):
        """Updates the Online Peers KPI card and the Online Peers preview list."""
        if not isinstance(uname_to_status, dict):
            return

        now = time.time()
        online_peers = {u: ts for u, ts in uname_to_status.items() if (now - ts) <= ONLINE_TIMEOUT and u != self.username}
        online_count = len(online_peers)

        # Update KPI card
        self.card_peers.set_value(f"{online_count} Online")
        self.card_peers.set_subtitle(f"{len(uname_to_status)} total discovered in swarm")

        # Clear existing list items safely
        self._clear_layout(self.peers_list_layout)

        if online_count == 0:
            self.empty_peers_lbl = QLabel("No peers currently online on the local network.")
            self.empty_peers_lbl.setFont(get_font(9))
            self.empty_peers_lbl.setAlignment(Qt.AlignCenter)
            self.empty_peers_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED}; padding: 22px 0px;")
            self.peers_list_layout.addWidget(self.empty_peers_lbl)
        else:
            # Show up to 5 online peers
            for uname, ts in list(online_peers.items())[:5]:
                peer_item = OnlinePeerItem(uname, ts, self)
                self.peers_list_layout.addWidget(peer_item)

    def update_shared_files_data(self, file_count: int, total_size_bytes: int = 0, folder_path: str = ""):
        """Updates the Shared Files KPI card with real local file counts."""
        size_str = format_bytes(total_size_bytes)
        self.card_shared.set_value(f"{file_count} Files ({size_str})")
        if folder_path:
            p = Path(folder_path)
            self.card_shared.set_subtitle(f"Folder: {p.name or folder_path}")
        else:
            self.card_shared.set_subtitle("Indexed in local share directory")

    def update_transfers_data(self, transfer_progress: dict[Path, TransferProgress], dir_progress: dict[Path, Any] = None):
        """Updates the Active Transfers KPI card and the Active Transfers stream list."""
        if not isinstance(transfer_progress, dict):
            return

        active_items = []
        for path, prog in transfer_progress.items():
            st = prog.get("status")
            if st in [TransferStatus.DOWNLOADING, TransferStatus.PAUSED]:
                active_items.append((path, prog))

        # Update KPI
        active_count = len(active_items)
        self.card_transfers.set_value(f"{active_count} Active")
        self.card_transfers.set_subtitle(f"{len(transfer_progress)} total in transfer queue")

        # Update Network Activity KPI card
        if active_count > 0:
            self.card_activity.set_value("Active")
            self.card_activity.set_subtitle(f"{active_count} transfer stream(s) in progress")
        else:
            self.card_activity.set_value("Idle")
            self.card_activity.set_subtitle("Bandwidth: —")

        # Clear list safely
        self._clear_layout(self.transfers_list_layout)

        if active_count == 0:
            self.empty_transfers_lbl = QLabel("Nothing is transferring right now.\nYour active downloads and uploads will appear here.")
            self.empty_transfers_lbl.setFont(get_font(9))
            self.empty_transfers_lbl.setAlignment(Qt.AlignCenter)
            self.empty_transfers_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED}; padding: 22px 0px; line-height: 1.4;")
            self.transfers_list_layout.addWidget(self.empty_transfers_lbl)
        else:
            for path, prog in active_items[:4]:
                fname = path.name if isinstance(path, Path) else str(path)
                curr_bytes = prog.get("progress", 0)
                total_bytes = prog.get("total", curr_bytes) if "total" in prog else curr_bytes
                status = prog.get("status", TransferStatus.DOWNLOADING)
                item_widget = ActiveTransferItem(fname, curr_bytes, total_bytes, status, direction="download", parent=self)
                self.transfers_list_layout.addWidget(item_widget)

    def add_activity_event(self, event_type: str, title: str, description: str = "", timestamp: float = None):
        """Adds a real event to the Recent Activity log and refreshes the display."""
        ts = timestamp or time.time()
        time_str = format_event_time(ts)

        icon_map = {
            "peer": "network",
            "transfer": "transfers",
            "message": "messages",
            "share": "folder",
            "server": "brand",
        }
        icon_name = icon_map.get(event_type, "brand")

        self._activities.insert(0, {
            "type": event_type,
            "title": title,
            "description": description,
            "time_str": time_str,
            "icon_name": icon_name,
        })
        # Keep latest 6 events
        self._activities = self._activities[:6]

        # Re-render activity list safely
        self._clear_layout(self.activity_list_layout)

        for ev in self._activities:
            item_w = ActivityLogItem(ev["title"], ev["description"], ev["time_str"], ev["icon_name"], self)
            self.activity_list_layout.addWidget(item_w)
