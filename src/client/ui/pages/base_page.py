"""Base Page container for PeerFlow modern content pages."""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ui.icons import get_svg_pixmap
from ui.theme import ThemeColors, ThemeMetrics, get_font


class BasePage(QWidget):
    """Reusable scrollable base page for PeerFlow ContentStack pages."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._init_base_layout()

    def _init_base_layout(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Scroll area for responsive resizing
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setStyleSheet("background: transparent; border: none;")

        self.content_widget = QWidget()
        self.content_widget.setStyleSheet("background: transparent;")
        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setContentsMargins(28, 24, 28, 28)
        self.content_layout.setSpacing(20)
        self.content_layout.setAlignment(Qt.AlignTop)

        self.scroll_area.setWidget(self.content_widget)
        root_layout.addWidget(self.scroll_area)

    def create_card(self, title: str = "", subtitle: str = "", icon_name: str = None) -> tuple[QWidget, QVBoxLayout]:
        """Creates a standardized modern elevated card container."""
        card = QWidget()
        card.setObjectName("ModernCard")
        card.setStyleSheet(f"""
            QWidget#ModernCard {{
                background-color: {ThemeColors.SURFACE};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_LG};
            }}
        """)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 20, 20, 20)
        card_layout.setSpacing(14)

        if title or icon_name:
            header_row = QWidget()
            header_layout = QHBoxLayout(header_row)
            header_layout.setContentsMargins(0, 0, 0, 0)
            header_layout.setSpacing(10)

            if icon_name:
                icon_lbl = QLabel()
                icon_lbl.setPixmap(get_svg_pixmap(icon_name, color=ThemeColors.PRIMARY, size=20))
                header_layout.addWidget(icon_lbl)

            text_box = QWidget()
            text_layout = QVBoxLayout(text_box)
            text_layout.setContentsMargins(0, 0, 0, 0)
            text_layout.setSpacing(2)

            if title:
                t_lbl = QLabel(title)
                t_lbl.setFont(get_font(12, bold=True))
                t_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY}; font-weight: 700;")
                text_layout.addWidget(t_lbl)

            if subtitle:
                s_lbl = QLabel(subtitle)
                s_lbl.setFont(get_font(9))
                s_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED};")
                text_layout.addWidget(s_lbl)

            header_layout.addWidget(text_box)
            header_layout.addStretch()
            card_layout.addWidget(header_row)

        return card, card_layout
