"""Modern Sidebar Component for PeerFlow."""

from PyQt5.QtCore import QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPainter, QPixmap
from PyQt5.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSpacerItem,
    QVBoxLayout,
    QWidget,
)

from ui.icons import get_svg_icon, get_svg_pixmap
from ui.theme import ThemeColors, ThemeMetrics, get_font


class NavButton(QPushButton):
    """Custom navigation item button for the sidebar with active indicators."""

    def __init__(self, page_id: str, label: str, icon_name: str, parent=None):
        super().__init__(parent)
        self.page_id = page_id
        self.label_text = label
        self.icon_name = icon_name
        self.is_active = False

        self.setText(f"   {label}")
        self.setFont(get_font(10, bold=False))
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(42)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.update_style()

    def set_active(self, active: bool):
        self.is_active = active
        self.update_style()

    def update_style(self):
        if self.is_active:
            self.setIcon(get_svg_icon(self.icon_name, normal_color=ThemeColors.PRIMARY, active_color=ThemeColors.PRIMARY, size=18))
            self.setStyleSheet(f"""
                QPushButton {{
                    background-color: {ThemeColors.SURFACE_ACTIVE};
                    color: {ThemeColors.TEXT_PRIMARY};
                    border: 1px solid {ThemeColors.BORDER};
                    border-left: 3px solid {ThemeColors.PRIMARY};
                    border-radius: {ThemeMetrics.RADIUS_SM};
                    text-align: left;
                    padding-left: 12px;
                    font-weight: 600;
                }}
            """)
        else:
            self.setIcon(get_svg_icon(self.icon_name, normal_color=ThemeColors.TEXT_SECONDARY, active_color=ThemeColors.TEXT_PRIMARY, size=18))
            self.setStyleSheet(f"""
                QPushButton {{
                    background-color: transparent;
                    color: {ThemeColors.TEXT_SECONDARY};
                    border: none;
                    border-left: 3px solid transparent;
                    border-radius: {ThemeMetrics.RADIUS_SM};
                    text-align: left;
                    padding-left: 12px;
                    font-weight: 500;
                }}
                QPushButton:hover {{
                    background-color: {ThemeColors.SURFACE_HOVER};
                    color: {ThemeColors.TEXT_PRIMARY};
                }}
            """)


class SidebarWidget(QWidget):
    """Modern left sidebar widget providing branding, navigation and user status."""

    page_changed = pyqtSignal(str)

    NAV_ITEMS = [
        ("dashboard", "Dashboard", "dashboard"),
        ("search", "Search", "search"),
        ("transfers", "Transfers", "transfers"),
        ("messages", "Messages", "messages"),
        ("network", "Network", "network"),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.nav_buttons: dict[str, NavButton] = {}
        self.current_page = "dashboard"

        self.setFixedWidth(240)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)
        self.setObjectName("SidebarWidget")
        self.setStyleSheet(f"""
            QWidget#SidebarWidget {{
                background-color: {ThemeColors.SURFACE};
                border-right: 1px solid {ThemeColors.BORDER};
            }}
        """)

        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(14, 18, 14, 16)
        main_layout.setSpacing(6)

        # --- Brand / Logo Section ---
        brand_container = QWidget()
        brand_layout = QHBoxLayout(brand_container)
        brand_layout.setContentsMargins(4, 4, 4, 14)
        brand_layout.setSpacing(10)

        # Brand Icon Badge
        self.logo_label = QLabel()
        self.logo_label.setFixedSize(36, 36)
        self.logo_label.setStyleSheet(f"""
            QLabel {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                                            stop:0 {ThemeColors.PRIMARY}, stop:1 {ThemeColors.PRIMARY_ACTIVE});
                border-radius: 8px;
            }}
        """)
        self.logo_label.setAlignment(Qt.AlignCenter)
        self.logo_label.setPixmap(get_svg_pixmap("brand", color="#FFFFFF", size=20))
        brand_layout.addWidget(self.logo_label)

        # Brand Text Info
        brand_text_container = QWidget()
        brand_text_layout = QVBoxLayout(brand_text_container)
        brand_text_layout.setContentsMargins(0, 0, 0, 0)
        brand_text_layout.setSpacing(0)

        self.brand_title = QLabel("PeerFlow")
        self.brand_title.setFont(get_font(13, bold=True))
        self.brand_title.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY}; font-weight: 700;")
        brand_text_layout.addWidget(self.brand_title)

        self.brand_sub = QLabel("P2P File Transfer")
        self.brand_sub.setFont(get_font(8))
        self.brand_sub.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED};")
        brand_text_layout.addWidget(self.brand_sub)

        brand_layout.addWidget(brand_text_container)
        brand_layout.addStretch()
        main_layout.addWidget(brand_container)

        # Section Header: MAIN MENU
        menu_label = QLabel("MAIN MENU")
        menu_label.setFont(get_font(8, bold=True))
        menu_label.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED}; padding-left: 8px; margin-bottom: 2px;")
        main_layout.addWidget(menu_label)

        # --- Navigation Items ---
        for page_id, label, icon_name in self.NAV_ITEMS:
            btn = NavButton(page_id, label, icon_name, self)
            btn.clicked.connect(lambda checked, pid=page_id: self.navigate_to(pid))
            self.nav_buttons[page_id] = btn
            main_layout.addWidget(btn)

        # Flexible Spacer
        main_layout.addSpacerItem(QSpacerItem(20, 40, QSizePolicy.Minimum, QSizePolicy.Expanding))

        # Divider
        divider = QFrame()
        divider.setFrameShape(QFrame.HLine)
        divider.setFrameShadow(QFrame.Sunken)
        divider.setStyleSheet(f"background-color: {ThemeColors.BORDER}; border: none; max-height: 1px; margin: 6px 0px;")
        main_layout.addWidget(divider)

        # --- Settings Navigation ---
        self.btn_settings = NavButton("settings", "Settings", "settings", self)
        self.btn_settings.clicked.connect(lambda checked: self.navigate_to("settings"))
        self.nav_buttons["settings"] = self.btn_settings
        main_layout.addWidget(self.btn_settings)

        # --- User Profile & Status Section ---
        self.user_card = QWidget()
        self.user_card.setObjectName("UserCard")
        self.user_card.setStyleSheet(f"""
            QWidget#UserCard {{
                background-color: {ThemeColors.SURFACE_ELEVATED};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_MD};
                padding: 4px;
            }}
        """)
        user_layout = QHBoxLayout(self.user_card)
        user_layout.setContentsMargins(10, 8, 10, 8)
        user_layout.setSpacing(10)

        # Avatar circle
        self.avatar_label = QLabel("U")
        self.avatar_label.setFixedSize(32, 32)
        self.avatar_label.setAlignment(Qt.AlignCenter)
        self.avatar_label.setFont(get_font(10, bold=True))
        self.avatar_label.setStyleSheet(f"""
            QLabel {{
                background-color: {ThemeColors.SURFACE_ACTIVE};
                color: {ThemeColors.PRIMARY_HOVER};
                border: 1px solid {ThemeColors.BORDER_LIGHT};
                border-radius: 16px;
            }}
        """)
        user_layout.addWidget(self.avatar_label)

        # Username & Status Indicator
        user_meta = QWidget()
        user_meta_layout = QVBoxLayout(user_meta)
        user_meta_layout.setContentsMargins(0, 0, 0, 0)
        user_meta_layout.setSpacing(2)

        self.lbl_username = QLabel("User")
        self.lbl_username.setFont(get_font(9, bold=True))
        self.lbl_username.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY};")
        user_meta_layout.addWidget(self.lbl_username)

        status_row = QWidget()
        status_row_layout = QHBoxLayout(status_row)
        status_row_layout.setContentsMargins(0, 0, 0, 0)
        status_row_layout.setSpacing(5)

        self.status_dot = QLabel("●")
        self.status_dot.setFont(get_font(8))
        self.status_dot.setStyleSheet(f"color: {ThemeColors.SUCCESS};")
        status_row_layout.addWidget(self.status_dot)

        self.lbl_status = QLabel("Online")
        self.lbl_status.setFont(get_font(8))
        self.lbl_status.setStyleSheet(f"color: {ThemeColors.TEXT_SECONDARY};")
        status_row_layout.addWidget(self.lbl_status)
        status_row_layout.addStretch()

        user_meta_layout.addWidget(status_row)
        user_layout.addWidget(user_meta)
        user_layout.addStretch()

        main_layout.addWidget(self.user_card)

        # Set default active page
        self.set_active_page("dashboard")

    def navigate_to(self, page_id: str):
        self.set_active_page(page_id)
        self.page_changed.emit(page_id)

    def set_active_page(self, page_id: str):
        self.current_page = page_id
        for pid, btn in self.nav_buttons.items():
            btn.set_active(pid == page_id)

    def set_user_info(self, username: str, status_text: str = "Online", is_online: bool = True):
        display_name = username if username else "User"
        self.lbl_username.setText(display_name)
        self.avatar_label.setText(display_name[0].upper() if display_name else "U")
        self.lbl_status.setText(status_text)
        color = ThemeColors.SUCCESS if is_online else ThemeColors.WARNING
        self.status_dot.setStyleSheet(f"color: {color};")
