"""Modern TopBar Component for PeerFlow."""

from PyQt5.QtCore import QSize, Qt, pyqtSignal
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ui.icons import get_svg_icon, get_svg_pixmap
from ui.theme import ThemeColors, ThemeMetrics, get_font


class TopBarWidget(QWidget):
    """Modern header top bar displaying current page title, breadcrumbs, and live network status."""

    settings_clicked = pyqtSignal()
    refresh_clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(64)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setObjectName("TopBarWidget")
        self.setStyleSheet(f"""
            QWidget#TopBarWidget {{
                background-color: {ThemeColors.SURFACE};
                border-bottom: 1px solid {ThemeColors.BORDER};
            }}
        """)
        self._init_ui()

    def _init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(24, 12, 24, 12)
        layout.setSpacing(16)

        # --- Left: Page Title & Breadcrumb ---
        title_container = QWidget()
        title_layout = QVBoxLayout(title_container)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(1)

        self.lbl_title = QLabel("Dashboard")
        self.lbl_title.setFont(get_font(14, bold=True))
        self.lbl_title.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY}; font-weight: 700;")
        title_layout.addWidget(self.lbl_title)

        self.lbl_subtitle = QLabel("Overview of your network activity and transfers")
        self.lbl_subtitle.setFont(get_font(8))
        self.lbl_subtitle.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED};")
        title_layout.addWidget(self.lbl_subtitle)

        layout.addWidget(title_container)
        layout.addStretch()

        # --- Right: Network Connection Status Pill ---
        self.status_pill = QWidget()
        self.status_pill.setObjectName("StatusPill")
        self.status_pill.setStyleSheet(f"""
            QWidget#StatusPill {{
                background-color: {ThemeColors.SURFACE_ELEVATED};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_FULL};
                padding: 4px 12px;
            }}
        """)
        pill_layout = QHBoxLayout(self.status_pill)
        pill_layout.setContentsMargins(10, 5, 12, 5)
        pill_layout.setSpacing(8)

        self.indicator_dot = QLabel("●")
        self.indicator_dot.setFont(get_font(9, bold=True))
        self.indicator_dot.setStyleSheet(f"color: {ThemeColors.SUCCESS};")
        pill_layout.addWidget(self.indicator_dot)

        self.lbl_connection = QLabel("Connected")
        self.lbl_connection.setFont(get_font(9, bold=True))
        self.lbl_connection.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY};")
        pill_layout.addWidget(self.lbl_connection)

        self.lbl_server_info = QLabel("")
        self.lbl_server_info.setFont(get_font(8))
        self.lbl_server_info.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED};")
        pill_layout.addWidget(self.lbl_server_info)

        layout.addWidget(self.status_pill)

        # Quick Settings Icon Button
        self.btn_quick_settings = QPushButton()
        self.btn_quick_settings.setFixedSize(36, 36)
        self.btn_quick_settings.setCursor(Qt.PointingHandCursor)
        self.btn_quick_settings.setIcon(get_svg_icon("settings", normal_color=ThemeColors.TEXT_SECONDARY, active_color=ThemeColors.TEXT_PRIMARY, size=18))
        self.btn_quick_settings.setToolTip("Open Settings")
        self.btn_quick_settings.setStyleSheet(f"""
            QPushButton {{
                background-color: {ThemeColors.SURFACE_ELEVATED};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_SM};
            }}
            QPushButton:hover {{
                background-color: {ThemeColors.SURFACE_HOVER};
                border-color: {ThemeColors.BORDER_LIGHT};
            }}
        """)
        self.btn_quick_settings.clicked.connect(self.settings_clicked.emit)
        layout.addWidget(self.btn_quick_settings)

    def set_title(self, title: str, subtitle: str = ""):
        self.lbl_title.setText(title)
        self.lbl_subtitle.setText(subtitle)

    def set_connection_status(self, is_connected: bool, status_text: str = "Connected", server_info: str = ""):
        color = ThemeColors.SUCCESS if is_connected else (ThemeColors.WARNING if status_text.lower() == "connecting..." else ThemeColors.DANGER)
        self.indicator_dot.setStyleSheet(f"color: {color};")
        self.lbl_connection.setText(status_text)
        if server_info:
            self.lbl_server_info.setText(f"({server_info})")
            self.lbl_server_info.show()
        else:
            self.lbl_server_info.hide()
