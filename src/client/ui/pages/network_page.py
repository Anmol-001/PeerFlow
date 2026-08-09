"""Network / Peers Center for PeerFlow."""

import time
from PyQt5.QtCore import Qt, pyqtSignal, QSize
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
    QScrollArea,
    QLineEdit,
    QGridLayout,
    QSpacerItem,
    QSizePolicy
)

from ui.icons import get_svg_icon, get_svg_pixmap
from ui.pages.base_page import BasePage
from ui.theme import ThemeColors, ThemeMetrics, get_font


class PeerCard(QWidget):
    """Visual representation of a single peer in the network."""
    message_requested = pyqtSignal(str)
    search_requested = pyqtSignal(str)

    def __init__(self, username, is_online, last_seen, ip_address, parent=None):
        super().__init__(parent)
        self.username = username
        self.is_online = is_online
        self.last_seen = last_seen
        self.ip_address = ip_address
        self._build_ui()

    def _build_ui(self):
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {ThemeColors.SURFACE_ELEVATED};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_MD};
            }}
            QWidget:hover {{
                border: 1px solid {ThemeColors.BORDER_LIGHT};
                background-color: {ThemeColors.SURFACE_HOVER};
            }}
        """)
        self.setFixedSize(320, 160)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(10)

        # Header: Avatar + Info
        header_layout = QHBoxLayout()
        header_layout.setSpacing(12)

        # Avatar
        self.avatar_label = QLabel()
        self.avatar_label.setFixedSize(48, 48)
        self.avatar_label.setAlignment(Qt.AlignCenter)
        self.avatar_label.setFont(get_font(14, bold=True))
        
        avatar_text = self.username[:2].upper() if len(self.username) >= 2 else self.username.upper()
        self.avatar_label.setText(avatar_text)
        
        if self.is_online:
            av_bg = ThemeColors.SUCCESS_SUBTLE
            av_color = ThemeColors.SUCCESS
        else:
            av_bg = "rgba(156, 163, 175, 0.15)"
            av_color = ThemeColors.TEXT_SECONDARY

        self.avatar_label.setStyleSheet(f"""
            QLabel {{
                background-color: {av_bg};
                color: {av_color};
                border-radius: 24px;
                border: none;
            }}
            QLabel:hover {{
                border: none;
                background-color: {av_bg};
            }}
        """)
        header_layout.addWidget(self.avatar_label)

        # Info Box
        info_layout = QVBoxLayout()
        info_layout.setSpacing(2)

        # Username + Status indicator
        name_status_layout = QHBoxLayout()
        name_status_layout.setSpacing(6)
        
        status_dot = QLabel("●" if self.is_online else "○")
        status_dot.setFont(get_font(10))
        status_dot.setStyleSheet(f"color: {ThemeColors.SUCCESS if self.is_online else ThemeColors.TEXT_MUTED}; border: none; background: transparent;")
        name_status_layout.addWidget(status_dot)

        name_label = QLabel(self.username)
        name_label.setFont(get_font(11, bold=True))
        name_label.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY}; border: none; background: transparent;")
        name_status_layout.addWidget(name_label)
        name_status_layout.addStretch()

        info_layout.addLayout(name_status_layout)

        # IP Address
        ip_label = QLabel(self.ip_address if self.ip_address else "IP Unknown")
        ip_label.setFont(get_font(9))
        ip_label.setStyleSheet(f"color: {ThemeColors.TEXT_SECONDARY}; border: none; background: transparent;")
        info_layout.addWidget(ip_label)

        header_layout.addLayout(info_layout)
        header_layout.addStretch()
        main_layout.addLayout(header_layout)

        # Stats Row
        stats_layout = QHBoxLayout()
        shared_lbl = QLabel("-- shared files")
        shared_lbl.setFont(get_font(9))
        shared_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED}; border: none; background: transparent;")
        stats_layout.addWidget(shared_lbl)
        stats_layout.addStretch()
        
        seen_str = "Now" if self.is_online else "Offline"
        if not self.is_online and self.last_seen:
            diff = int(time.time() - self.last_seen)
            if diff < 60:
                seen_str = f"{diff}s ago"
            elif diff < 3600:
                seen_str = f"{diff // 60}m ago"
            else:
                seen_str = f"{diff // 3600}h ago"

        seen_lbl = QLabel(f"Seen: {seen_str}")
        seen_lbl.setFont(get_font(9))
        seen_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED}; border: none; background: transparent;")
        stats_layout.addWidget(seen_lbl)
        
        main_layout.addLayout(stats_layout)
        
        main_layout.addStretch()

        # Actions
        actions_layout = QHBoxLayout()
        actions_layout.setSpacing(10)
        
        self.btn_search = QPushButton("Search Files")
        self.btn_search.setIcon(get_svg_icon("search", ThemeColors.PRIMARY, ThemeColors.PRIMARY_HOVER))
        self.btn_search.setCursor(Qt.PointingHandCursor)
        self.btn_search.setFixedHeight(32)
        self.btn_search.setStyleSheet(f"""
            QPushButton {{
                background-color: {ThemeColors.PRIMARY_SUBTLE};
                color: {ThemeColors.PRIMARY};
                border: none;
                border-radius: {ThemeMetrics.RADIUS_SM};
                font-weight: bold;
                padding: 0 12px;
            }}
            QPushButton:hover {{
                background-color: {ThemeColors.PRIMARY};
                color: {ThemeColors.TEXT_ON_PRIMARY};
            }}
        """)
        self.btn_search.clicked.connect(lambda: self.search_requested.emit(self.username))
        actions_layout.addWidget(self.btn_search)

        self.btn_message = QPushButton("Message")
        self.btn_message.setIcon(get_svg_icon("message_circle", ThemeColors.TEXT_PRIMARY, ThemeColors.TEXT_PRIMARY))
        self.btn_message.setCursor(Qt.PointingHandCursor)
        self.btn_message.setFixedHeight(32)
        self.btn_message.setStyleSheet(f"""
            QPushButton {{
                background-color: {ThemeColors.SURFACE};
                color: {ThemeColors.TEXT_PRIMARY};
                border: 1px solid {ThemeColors.BORDER_LIGHT};
                border-radius: {ThemeMetrics.RADIUS_SM};
                font-weight: bold;
                padding: 0 12px;
            }}
            QPushButton:hover {{
                background-color: {ThemeColors.SURFACE_HOVER};
            }}
        """)
        self.btn_message.clicked.connect(lambda: self.message_requested.emit(self.username))
        actions_layout.addWidget(self.btn_message)
        
        main_layout.addLayout(actions_layout)


class NetworkPage(BasePage):
    """Network / Peers Center displaying active network topology and peers."""

    message_requested = pyqtSignal(str)
    search_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        
        self.is_connected = False
        self.server_ip = ""
        self.online_peers_count = 0
        self.shared_files_count = 0
        self.active_transfers_count = 0
        
        self.known_peers = {}
        self.uname_to_ip = {}
        
        self._build_page()

    def _build_page(self):
        # 1. Page Header and KPIs
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 16)
        
        title_layout = QVBoxLayout()
        title_lbl = QLabel("Network")
        title_lbl.setFont(get_font(24, bold=True))
        title_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY};")
        title_layout.addWidget(title_lbl)
        
        sub_lbl = QLabel("Connected peers and network activity.")
        sub_lbl.setFont(get_font(11))
        sub_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_SECONDARY};")
        title_layout.addWidget(sub_lbl)
        
        header_layout.addLayout(title_layout)
        header_layout.addStretch()
        
        # Connection status corner
        self.conn_status_container = QWidget()
        conn_layout = QVBoxLayout(self.conn_status_container)
        conn_layout.setContentsMargins(0, 0, 0, 0)
        conn_layout.setSpacing(4)
        conn_layout.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        
        self.conn_status_lbl = QLabel("🔴 Offline")
        self.conn_status_lbl.setFont(get_font(12, bold=True))
        self.conn_status_lbl.setStyleSheet(f"color: {ThemeColors.DANGER};")
        self.conn_status_lbl.setAlignment(Qt.AlignRight)
        conn_layout.addWidget(self.conn_status_lbl)
        
        self.server_ip_lbl = QLabel("Server: --")
        self.server_ip_lbl.setFont(get_font(10))
        self.server_ip_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED};")
        self.server_ip_lbl.setAlignment(Qt.AlignRight)
        conn_layout.addWidget(self.server_ip_lbl)
        
        header_layout.addWidget(self.conn_status_container)
        
        self.content_layout.addLayout(header_layout)

        # 2. KPI Summary Cards
        kpi_layout = QHBoxLayout()
        kpi_layout.setSpacing(16)
        kpi_layout.setContentsMargins(0, 0, 0, 16)
        
        self.kpi_peers = self._create_kpi_card("Online Peers", "0", "users")
        self.kpi_shared = self._create_kpi_card("Shared Files", "0", "folder")
        self.kpi_transfers = self._create_kpi_card("Active Transfers", "0", "download")
        
        kpi_layout.addWidget(self.kpi_peers)
        kpi_layout.addWidget(self.kpi_shared)
        kpi_layout.addWidget(self.kpi_transfers)
        kpi_layout.addStretch()
        
        self.content_layout.addLayout(kpi_layout)

        # 3. Peer List Header and Search
        list_header_layout = QHBoxLayout()
        list_header_layout.setContentsMargins(0, 8, 0, 16)
        
        peers_title = QLabel("Discovered Peers")
        peers_title.setFont(get_font(16, bold=True))
        peers_title.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY};")
        list_header_layout.addWidget(peers_title)
        list_header_layout.addStretch()
        
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("🔍 Search peers...")
        self.search_input.setFixedWidth(250)
        self.search_input.setFixedHeight(36)
        self.search_input.setFont(get_font(10))
        self.search_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {ThemeColors.SURFACE_ELEVATED};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_SM};
                color: {ThemeColors.TEXT_PRIMARY};
                padding: 0 12px;
            }}
            QLineEdit:focus {{
                border: 1px solid {ThemeColors.PRIMARY};
                background-color: {ThemeColors.SURFACE_HOVER};
            }}
        """)
        self.search_input.textChanged.connect(self._filter_peers)
        list_header_layout.addWidget(self.search_input)
        
        self.content_layout.addLayout(list_header_layout)

        # 4. Peer Grid and Empty States
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QScrollArea.NoFrame)
        self.scroll_area.setStyleSheet(f"background-color: transparent;")
        
        self.grid_container = QWidget()
        self.grid_container.setStyleSheet(f"background-color: transparent;")
        self.grid_layout = QGridLayout(self.grid_container)
        self.grid_layout.setContentsMargins(0, 0, 0, 0)
        self.grid_layout.setSpacing(16)
        self.grid_layout.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        
        self.scroll_area.setWidget(self.grid_container)
        self.content_layout.addWidget(self.scroll_area, stretch=1)
        
        # Empty States
        self.empty_offline = self._create_empty_state(
            "network",
            "Network unavailable",
            "Connect to the PeerFlow server to discover peers."
        )
        self.empty_no_peers = self._create_empty_state(
            "users",
            "No peers online",
            "Other connected PeerFlow users will appear here."
        )
        self.empty_no_results = self._create_empty_state(
            "search",
            "No peers found",
            "Try adjusting your search filter."
        )
        
        self.content_layout.addWidget(self.empty_offline)
        self.content_layout.addWidget(self.empty_no_peers)
        self.content_layout.addWidget(self.empty_no_results)
        
        self._render_peers()

    def _create_kpi_card(self, title, initial_val, icon_name):
        card = QWidget()
        card.setFixedSize(220, 80)
        card.setStyleSheet(f"""
            QWidget {{
                background-color: {ThemeColors.SURFACE};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_MD};
            }}
        """)
        
        layout = QHBoxLayout(card)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        
        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_svg_pixmap(icon_name, color=ThemeColors.PRIMARY, size=28))
        icon_lbl.setStyleSheet("border: none; background: transparent;")
        layout.addWidget(icon_lbl)
        
        text_layout = QVBoxLayout()
        text_layout.setSpacing(2)
        text_layout.setAlignment(Qt.AlignVCenter)
        
        val_lbl = QLabel(initial_val)
        val_lbl.setFont(get_font(18, bold=True))
        val_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY}; border: none; background: transparent;")
        
        title_lbl = QLabel(title)
        title_lbl.setFont(get_font(10))
        title_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED}; border: none; background: transparent;")
        
        text_layout.addWidget(val_lbl)
        text_layout.addWidget(title_lbl)
        
        layout.addLayout(text_layout)
        
        # Attach label to card to update it later
        card.val_lbl = val_lbl
        return card

    def _create_empty_state(self, icon_name, title, subtitle):
        box = QWidget()
        box.setStyleSheet("background-color: transparent;")
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 60, 0, 60)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignCenter)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_svg_pixmap(icon_name, color=ThemeColors.TEXT_MUTED, size=56))
        icon_lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(icon_lbl)

        title_lbl = QLabel(title)
        title_lbl.setFont(get_font(14, bold=True))
        title_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_SECONDARY};")
        title_lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_lbl)

        sub_lbl = QLabel(subtitle)
        sub_lbl.setFont(get_font(10))
        sub_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED};")
        sub_lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(sub_lbl)
        
        box.hide()
        return box

    def set_connection_state(self, connected: bool, server_ip: str, error: str = ""):
        self.is_connected = connected
        self.server_ip = server_ip
        
        if connected:
            self.conn_status_lbl.setText("🟢 Connected")
            self.conn_status_lbl.setStyleSheet(f"color: {ThemeColors.SUCCESS};")
            self.server_ip_lbl.setText(f"Server: {server_ip}")
        else:
            self.conn_status_lbl.setText("🔴 Offline")
            self.conn_status_lbl.setStyleSheet(f"color: {ThemeColors.DANGER};")
            self.server_ip_lbl.setText("Server: --")
            self.online_peers_count = 0
            self.kpi_peers.val_lbl.setText("0")
        
        self._render_peers(self.search_input.text())

    def update_peers(self, new_status: dict, uname_to_ip: dict):
        """Updates the peer list from heartbeat status."""
        self.online_peers_count = len(new_status)
        self.kpi_peers.val_lbl.setText(str(self.online_peers_count))
        self.uname_to_ip = uname_to_ip
        
        # Merge new status into known peers
        for uname, timestamp in new_status.items():
            self.known_peers[uname] = {"online": True, "last_seen": timestamp}
            
        for uname in list(self.known_peers.keys()):
            if uname not in new_status:
                self.known_peers[uname]["online"] = False
                
        self._render_peers()

    def update_shared_files_data(self, count: int, total_size: int, share_path: str):
        self.shared_files_count = count
        self.kpi_shared.val_lbl.setText(str(count))

    def update_transfers_data(self, transfers_progress: dict, dir_progress: dict):
        # We define active transfers as items that are not at 100% and not failed.
        active = 0
        for md5, data in transfers_progress.items():
            if data.get("progress", 0.0) < 100.0 and data.get("status") != "failed":
                active += 1
                
        for dir_name, data in dir_progress.items():
            if data.get("progress", 0.0) < 100.0:
                active += 1
                
        self.active_transfers_count = active
        self.kpi_transfers.val_lbl.setText(str(active))

    def _filter_peers(self, text):
        self._render_peers(filter_text=text.strip().lower())

    def _render_peers(self, filter_text=""):
        # Clear existing grid
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
                
        if not self.is_connected:
            self._update_visibility()
            return
            
        visible_peers = 0
        row, col = 0, 0
        max_cols = 3  # Based on 320px width and typical responsive sizes
        
        # Sort peers: Online first, then alphabetical
        sorted_peers = sorted(
            self.known_peers.items(),
            key=lambda x: (not x[1]["online"], x[0].lower())
        )
        
        for uname, data in sorted_peers:
            if filter_text and filter_text not in uname.lower():
                continue
                
            ip = self.uname_to_ip.get(uname, "")
            card = PeerCard(uname, data["online"], data["last_seen"], ip)
            card.message_requested.connect(self.message_requested.emit)
            card.search_requested.connect(self.search_requested.emit)
            
            self.grid_layout.addWidget(card, row, col)
            visible_peers += 1
            col += 1
            if col >= max_cols:
                col = 0
                row += 1
                
        self.empty_no_results.setVisible(visible_peers == 0 and bool(filter_text))
        self._update_visibility(visible_peers)

    def _update_visibility(self, visible_peers=None):
        if not self.is_connected:
            self.scroll_area.hide()
            self.empty_no_peers.hide()
            self.empty_no_results.hide()
            self.empty_offline.show()
        elif visible_peers == 0 and not self.search_input.text():
            self.scroll_area.hide()
            self.empty_offline.hide()
            self.empty_no_results.hide()
            self.empty_no_peers.show()
        else:
            self.empty_offline.hide()
            self.empty_no_peers.hide()
            if visible_peers != 0:
                self.empty_no_results.hide()
                self.scroll_area.show()
