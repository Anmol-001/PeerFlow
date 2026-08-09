"""Search Page for PeerFlow.

Provides a modern, responsive full-page network search interface with real-time query execution,
rich result cards with file type detection, peer owner badges, client-side filtering,
and integrated P2P download initiation.
"""

from enum import Enum
from pathlib import Path
from typing import Optional

from PyQt5.QtCore import QSize, Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpacerItem,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ui.icons import get_svg_icon, get_svg_pixmap
from ui.pages.base_page import BasePage
from ui.theme import ThemeColors, ThemeMetrics, get_font
from utils.helpers import convert_size
from utils.types import ItemSearchResult


class SearchState(Enum):
    INITIAL = "initial"
    SEARCHING = "searching"
    RESULTS = "results"
    EMPTY = "empty"
    OFFLINE_ERROR = "offline_error"


def resolve_file_type_info(item_data: dict) -> tuple[str, str, str]:
    """Resolves (icon_name, type_label, category) from file item data.
    
    Category is one of: 'file', 'directory'.
    """
    is_dir = item_data.get("type") == "directory"
    if is_dir:
        return "folder", "Directory", "directory"

    name = item_data.get("name", "").lower()
    if name.endswith(".pdf"):
        return "file", "PDF Document", "file"
    elif name.endswith((".txt", ".md", ".doc", ".docx", ".rtf", ".odt", ".csv", ".json", ".xml", ".yaml", ".yml")):
        return "file", "Document", "file"
    elif name.endswith((".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm")):
        return "video", "Video", "file"
    elif name.endswith((".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a")):
        return "audio", "Audio", "file"
    elif name.endswith((".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".svg", ".ico")):
        return "image", "Image", "file"
    elif name.endswith((".zip", ".tar", ".gz", ".rar", ".7z", ".bz2", ".xz")):
        return "archive", "Archive", "file"
    elif name.endswith((".exe", ".msi", ".dmg", ".pkg", ".deb", ".rpm", ".sh", ".bat", ".py")):
        return "application", "Application / Script", "file"
    else:
        return "file", "File", "file"


class SearchResultCard(QFrame):
    """Modern card representing a single file or directory search result."""

    download_requested = pyqtSignal(dict)

    def __init__(self, result_item: ItemSearchResult, parent=None):
        super().__init__(parent)
        self.result_item = result_item
        self.item_data = result_item.get("data", {})
        self.owner = result_item.get("owner", "Unknown")
        self._build_card()

    def _build_card(self):
        self.setObjectName("SearchResultCard")
        self.setStyleSheet(f"""
            QFrame#SearchResultCard {{
                background-color: {ThemeColors.SURFACE};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_MD};
            }}
            QFrame#SearchResultCard:hover {{
                background-color: {ThemeColors.SURFACE_HOVER};
                border: 1px solid {ThemeColors.BORDER_LIGHT};
            }}
        """)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(16)

        icon_name, type_label, category = resolve_file_type_info(self.item_data)

        # --- 1. Left Icon Container ---
        icon_box = QFrame()
        icon_box.setFixedSize(44, 44)
        icon_box.setStyleSheet(f"""
            background-color: {ThemeColors.SURFACE_ELEVATED};
            border: 1px solid {ThemeColors.BORDER};
            border-radius: 8px;
        """)
        icon_layout = QVBoxLayout(icon_box)
        icon_layout.setContentsMargins(0, 0, 0, 0)
        icon_layout.setAlignment(Qt.AlignCenter)

        icon_color = ThemeColors.PRIMARY if category == "file" else ThemeColors.ACCENT
        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_svg_pixmap(icon_name, color=icon_color, size=22))
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_layout.addWidget(icon_lbl)

        layout.addWidget(icon_box)

        # --- 2. Middle Details ---
        mid_layout = QVBoxLayout()
        mid_layout.setContentsMargins(0, 0, 0, 0)
        mid_layout.setSpacing(4)

        # Filename
        name_lbl = QLabel(self.item_data.get("name", "Unnamed"))
        name_lbl.setFont(get_font(10, bold=True))
        name_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY};")
        name_lbl.setToolTip(self.item_data.get("path", ""))
        mid_layout.addWidget(name_lbl)

        # Meta row (Type • Shared by User)
        meta_row = QHBoxLayout()
        meta_row.setContentsMargins(0, 0, 0, 0)
        meta_row.setSpacing(8)

        # Type tag
        type_lbl = QLabel(type_label)
        type_lbl.setFont(get_font(9))
        type_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_SECONDARY};")
        meta_row.addWidget(type_lbl)

        # Dot separator
        dot_lbl = QLabel("•")
        dot_lbl.setFont(get_font(9))
        dot_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED};")
        meta_row.addWidget(dot_lbl)

        # Peer avatar badge
        peer_badge = QFrame()
        peer_badge.setStyleSheet(f"""
            background-color: {ThemeColors.SURFACE_ELEVATED};
            border-radius: 10px;
            padding: 1px 6px;
        """)
        peer_badge_layout = QHBoxLayout(peer_badge)
        peer_badge_layout.setContentsMargins(4, 1, 4, 1)
        peer_badge_layout.setSpacing(4)

        peer_dot = QLabel()
        peer_dot.setFixedSize(6, 6)
        peer_dot.setStyleSheet(f"background-color: {ThemeColors.SUCCESS}; border-radius: 3px;")
        peer_badge_layout.addWidget(peer_dot)

        peer_lbl = QLabel(f"Shared by {self.owner}")
        peer_lbl.setFont(get_font(8, bold=True))
        peer_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY};")
        peer_badge_layout.addWidget(peer_lbl)

        meta_row.addWidget(peer_badge)

        # Relative path info if nested
        rel_path = self.item_data.get("path", "")
        if "/" in rel_path or "\\" in rel_path:
            parent_dir = str(Path(rel_path).parent)
            if parent_dir and parent_dir != ".":
                path_dot = QLabel("•")
                path_dot.setFont(get_font(9))
                path_dot.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED};")
                meta_row.addWidget(path_dot)

                path_lbl = QLabel(parent_dir)
                path_lbl.setFont(get_font(8))
                path_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED};")
                path_lbl.setToolTip(rel_path)
                meta_row.addWidget(path_lbl)

        meta_row.addStretch()
        mid_layout.addLayout(meta_row)

        layout.addLayout(mid_layout, stretch=1)

        # --- 3. Right Size & Download Action ---
        right_layout = QHBoxLayout()
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(14)
        right_layout.setAlignment(Qt.AlignVCenter | Qt.AlignRight)

        # File Size
        size_bytes = self.item_data.get("size")
        if category == "directory":
            size_text = "Folder"
        elif size_bytes is not None:
            size_text = convert_size(size_bytes)
        else:
            size_text = "NA"

        size_lbl = QLabel(size_text)
        size_lbl.setFont(get_font(10, bold=True))
        size_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY};")
        size_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        size_lbl.setMinimumWidth(75)
        right_layout.addWidget(size_lbl)

        # Download Button
        self.btn_download = QPushButton()
        btn_label = " Download Folder" if category == "directory" else " Download"
        self.btn_download.setText(btn_label)
        self.btn_download.setIcon(get_svg_icon("download", normal_color="#FFFFFF", active_color="#FFFFFF", size=14))
        self.btn_download.setProperty("primary", True)
        self.btn_download.setCursor(Qt.PointingHandCursor)
        self.btn_download.setFixedHeight(34)
        self.btn_download.clicked.connect(self._on_download_clicked)
        right_layout.addWidget(self.btn_download)

        layout.addLayout(right_layout)

    def _on_download_clicked(self):
        """Disables button, shows confirmation state, and emits download request."""
        self.btn_download.setText(" Queued")
        self.btn_download.setIcon(get_svg_icon("check", normal_color="#FFFFFF", active_color="#FFFFFF", size=14))
        self.btn_download.setEnabled(False)
        self.download_requested.emit(self.result_item)


class SearchPage(BasePage):
    """Modern network search interface for PeerFlow."""

    search_requested = pyqtSignal(str)
    download_requested = pyqtSignal(dict)
    navigate_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.all_results: list[ItemSearchResult] = []
        self.filtered_results: list[ItemSearchResult] = []
        self.current_filter = "all"  # "all", "files", "directories"
        self.current_query = ""
        self.is_offline = False

        self._build_page()
        self.set_state(SearchState.INITIAL)

    def _build_page(self):
        """Constructs the modern search page layout."""
        main_layout = self.content_layout
        main_layout.setSpacing(16)

        # --- 1. Notification / Toast Confirmation Banner (Hidden by default) ---
        self.toast_frame = QFrame()
        self.toast_frame.setObjectName("ToastFrame")
        self.toast_frame.setStyleSheet(f"""
            QFrame#ToastFrame {{
                background-color: {ThemeColors.SURFACE_ELEVATED};
                border: 1px solid {ThemeColors.PRIMARY};
                border-radius: {ThemeMetrics.RADIUS_SM};
            }}
        """)
        self.toast_layout = QHBoxLayout(self.toast_frame)
        self.toast_layout.setContentsMargins(14, 10, 14, 10)
        self.toast_layout.setSpacing(12)

        toast_icon = QLabel()
        toast_icon.setPixmap(get_svg_pixmap("check", color=ThemeColors.SUCCESS, size=18))
        self.toast_layout.addWidget(toast_icon)

        self.lbl_toast_msg = QLabel("Download initiated")
        self.lbl_toast_msg.setFont(get_font(9, bold=True))
        self.lbl_toast_msg.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY};")
        self.toast_layout.addWidget(self.lbl_toast_msg, stretch=1)

        self.btn_view_transfers = QPushButton("View Transfers →")
        self.btn_view_transfers.setProperty("ghost", True)
        self.btn_view_transfers.setFont(get_font(9, bold=True))
        self.btn_view_transfers.setCursor(Qt.PointingHandCursor)
        self.btn_view_transfers.clicked.connect(lambda: self.navigate_requested.emit("transfers"))
        self.toast_layout.addWidget(self.btn_view_transfers)

        self.toast_frame.setVisible(False)
        main_layout.addWidget(self.toast_frame)

        # --- 2. Search Input Card ---
        search_card, search_layout = self.create_card(
            "Search the Network",
            "Find files and directories shared by your connected peers in real-time.",
            "search"
        )
        search_card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        input_row = QHBoxLayout()
        input_row.setSpacing(10)

        # Search icon prefix box
        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText("Search files by name, extension (e.g. .pdf, .mp4), or keyword...")
        self.txt_search.setFixedHeight(42)
        self.txt_search.setFont(get_font(10))
        self.txt_search.returnPressed.connect(self._on_search_triggered)
        input_row.addWidget(self.txt_search, stretch=1)

        # Search action button
        self.btn_search = QPushButton("  Search")
        self.btn_search.setIcon(get_svg_icon("search", normal_color="#FFFFFF", active_color="#FFFFFF", size=16))
        self.btn_search.setProperty("primary", True)
        self.btn_search.setCursor(Qt.PointingHandCursor)
        self.btn_search.setFixedHeight(42)
        self.btn_search.setMinimumWidth(110)
        self.btn_search.clicked.connect(self._on_search_triggered)
        input_row.addWidget(self.btn_search)

        search_layout.addLayout(input_row)
        main_layout.addWidget(search_card)

        # --- 3. Results Header & Filter Bar (Shown in RESULTS state) ---
        self.filter_bar = QWidget()
        filter_bar_layout = QHBoxLayout(self.filter_bar)
        filter_bar_layout.setContentsMargins(4, 0, 4, 0)
        filter_bar_layout.setSpacing(10)

        self.lbl_results_count = QLabel("0 results found")
        self.lbl_results_count.setFont(get_font(10, bold=True))
        self.lbl_results_count.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY};")
        filter_bar_layout.addWidget(self.lbl_results_count)

        filter_bar_layout.addStretch()

        # Filter Pills
        self.btn_filter_all = QPushButton("All")
        self.btn_filter_all.setFixedHeight(28)
        self.btn_filter_all.setFont(get_font(8, bold=True))
        self.btn_filter_all.setCursor(Qt.PointingHandCursor)
        self.btn_filter_all.clicked.connect(lambda: self._set_filter("all"))
        filter_bar_layout.addWidget(self.btn_filter_all)

        self.btn_filter_files = QPushButton("Files")
        self.btn_filter_files.setFixedHeight(28)
        self.btn_filter_files.setFont(get_font(8, bold=True))
        self.btn_filter_files.setCursor(Qt.PointingHandCursor)
        self.btn_filter_files.clicked.connect(lambda: self._set_filter("files"))
        filter_bar_layout.addWidget(self.btn_filter_files)

        self.btn_filter_folders = QPushButton("Folders")
        self.btn_filter_folders.setFixedHeight(28)
        self.btn_filter_folders.setFont(get_font(8, bold=True))
        self.btn_filter_folders.setCursor(Qt.PointingHandCursor)
        self.btn_filter_folders.clicked.connect(lambda: self._set_filter("directories"))
        filter_bar_layout.addWidget(self.btn_filter_folders)

        self.filter_bar.setVisible(False)
        main_layout.addWidget(self.filter_bar)

        # --- 4. Central State Container (Scrollable Results & State Messages) ---
        self.state_stack = QStackedWidget()
        self.state_stack.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        # 4.1 State 0: Initial Ready State
        self.page_initial = self._create_state_box(
            "search",
            ThemeColors.PRIMARY,
            "Search your network",
            "Find files and folders shared by connected peers across the local swarm."
        )
        self.state_stack.addWidget(self.page_initial)

        # 4.2 State 1: Searching / Loading State
        self.page_searching = self._create_state_box(
            "refresh",
            ThemeColors.ACCENT,
            "Searching network...",
            "Looking across connected peers for matching files and directories."
        )
        self.state_stack.addWidget(self.page_searching)

        # 4.3 State 2: Results List (Scrollable)
        self.results_scroll = QScrollArea()
        self.results_scroll.setWidgetResizable(True)
        self.results_scroll.setFrameShape(QFrame.NoFrame)
        self.results_scroll.setStyleSheet("background: transparent;")

        self.results_container = QWidget()
        self.results_container.setStyleSheet("background: transparent;")
        self.results_layout = QVBoxLayout(self.results_container)
        self.results_layout.setContentsMargins(0, 0, 0, 0)
        self.results_layout.setSpacing(10)
        self.results_layout.addStretch()

        self.results_scroll.setWidget(self.results_container)
        self.state_stack.addWidget(self.results_scroll)

        # 4.4 State 3: Empty Results State
        self.page_empty = self._create_state_box(
            "folder",
            ThemeColors.TEXT_MUTED,
            "No files found",
            "Try another search term or check if peers are actively online."
        )
        self.state_stack.addWidget(self.page_empty)

        # 4.5 State 4: Offline / Error State
        self.page_offline = self._create_state_box(
            "alert",
            ThemeColors.DANGER,
            "Search unavailable",
            "Connect to the PeerFlow server to discover files across the network."
        )
        self.state_stack.addWidget(self.page_offline)

        main_layout.addWidget(self.state_stack, stretch=1)
        self._update_filter_button_styles()

    def _create_state_box(self, icon_name: str, icon_color: str, title: str, subtitle: str) -> QWidget:
        """Helper to create a centered modern state message card."""
        box = QWidget()
        box_layout = QVBoxLayout(box)
        box_layout.setContentsMargins(0, 60, 0, 60)
        box_layout.setSpacing(12)
        box_layout.setAlignment(Qt.AlignCenter)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_svg_pixmap(icon_name, color=icon_color, size=52))
        icon_lbl.setAlignment(Qt.AlignCenter)
        box_layout.addWidget(icon_lbl)

        title_lbl = QLabel(title)
        title_lbl.setFont(get_font(12, bold=True))
        title_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY};")
        title_lbl.setAlignment(Qt.AlignCenter)
        box_layout.addWidget(title_lbl)

        sub_lbl = QLabel(subtitle)
        sub_lbl.setFont(get_font(9))
        sub_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED};")
        sub_lbl.setAlignment(Qt.AlignCenter)
        box_layout.addWidget(sub_lbl)

        return box

    def set_connection_state(self, is_connected: bool, server_ip: str = ""):
        """Updates search availability based on connection state."""
        self.is_offline = not is_connected
        if self.is_offline:
            if self.state_stack.currentIndex() != 1:  # Not during active searching
                self.set_state(SearchState.OFFLINE_ERROR)
        else:
            if self.state_stack.currentIndex() == 4:  # Was offline state
                self.set_state(SearchState.INITIAL)

    def set_state(self, state: SearchState):
        """Switches the active display state container."""
        state_indexes = {
            SearchState.INITIAL: 0,
            SearchState.SEARCHING: 1,
            SearchState.RESULTS: 2,
            SearchState.EMPTY: 3,
            SearchState.OFFLINE_ERROR: 4,
        }
        idx = state_indexes.get(state, 0)
        self.state_stack.setCurrentIndex(idx)
        self.filter_bar.setVisible(state == SearchState.RESULTS)

    def _on_search_triggered(self):
        """Validates query and initiates network search."""
        query = self.txt_search.text().strip()
        if not query:
            return

        if self.is_offline:
            self.set_state(SearchState.OFFLINE_ERROR)
            return

        self.current_query = query
        self.set_state(SearchState.SEARCHING)
        self.search_requested.emit(query)

    def set_search_results(self, results: list[ItemSearchResult]):
        """Renders search results received from the network."""
        self.all_results = results or []
        if not self.all_results:
            self.set_state(SearchState.EMPTY)
            return

        self.current_filter = "all"
        self._apply_filter_and_render()
        self.set_state(SearchState.RESULTS)

    def set_search_error(self, err_msg: str):
        """Displays search error / offline failure state."""
        self.set_state(SearchState.OFFLINE_ERROR)

    def _set_filter(self, filter_name: str):
        """Changes active filter ('all', 'files', 'directories') and re-renders results."""
        if self.current_filter != filter_name:
            self.current_filter = filter_name
            self._update_filter_button_styles()
            self._apply_filter_and_render()

    def _update_filter_button_styles(self):
        """Updates active styling on filter pills."""
        active_style = f"""
            QPushButton {{
                background-color: {ThemeColors.PRIMARY};
                color: #FFFFFF;
                border: 1px solid {ThemeColors.PRIMARY};
                border-radius: 14px;
                padding: 4px 12px;
            }}
        """
        inactive_style = f"""
            QPushButton {{
                background-color: {ThemeColors.SURFACE_ELEVATED};
                color: {ThemeColors.TEXT_SECONDARY};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: 14px;
                padding: 4px 12px;
            }}
            QPushButton:hover {{
                background-color: {ThemeColors.SURFACE_HOVER};
                color: {ThemeColors.TEXT_PRIMARY};
            }}
        """
        self.btn_filter_all.setStyleSheet(active_style if self.current_filter == "all" else inactive_style)
        self.btn_filter_files.setStyleSheet(active_style if self.current_filter == "files" else inactive_style)
        self.btn_filter_folders.setStyleSheet(active_style if self.current_filter == "directories" else inactive_style)

    def _apply_filter_and_render(self):
        """Filters the cached results client-side and renders cards."""
        # 1. Filter results
        if self.current_filter == "files":
            self.filtered_results = [r for r in self.all_results if r.get("data", {}).get("type") != "directory"]
        elif self.current_filter == "directories":
            self.filtered_results = [r for r in self.all_results if r.get("data", {}).get("type") == "directory"]
        else:
            self.filtered_results = list(self.all_results)

        # 2. Update count text
        total = len(self.all_results)
        files_cnt = sum(1 for r in self.all_results if r.get("data", {}).get("type") != "directory")
        folders_cnt = sum(1 for r in self.all_results if r.get("data", {}).get("type") == "directory")

        self.btn_filter_all.setText(f"All ({total})")
        self.btn_filter_files.setText(f"Files ({files_cnt})")
        self.btn_filter_folders.setText(f"Folders ({folders_cnt})")

        filtered_count = len(self.filtered_results)
        query_suffix = f" for '{self.current_query}'" if self.current_query else ""
        self.lbl_results_count.setText(f"{filtered_count} result{'s' if filtered_count != 1 else ''} found{query_suffix}")

        # 3. Clear existing cards
        while self.results_layout.count() > 0:
            item = self.results_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        # 4. Render new cards
        for item in self.filtered_results:
            card = SearchResultCard(item)
            card.download_requested.connect(self._on_download_requested)
            self.results_layout.addWidget(card)

        # Final stretch
        self.results_layout.addStretch()

    def _on_download_requested(self, item: ItemSearchResult):
        """Handles download request from a card."""
        fname = item.get("data", {}).get("name", "file")
        self.show_download_started(fname)
        self.download_requested.emit(item)

    def show_download_started(self, filename: str):
        """Displays the confirmation toast banner with shortcut to Transfers."""
        self.lbl_toast_msg.setText(f"Download started for '{filename}'")
        self.toast_frame.setVisible(True)
