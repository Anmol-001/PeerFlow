"""PeerFlow Modern Design System & Theme Tokens for PyQt5."""

from PyQt5.QtGui import QFont


class ThemeColors:
    # Backgrounds & Surfaces
    BG_DARK = "#0F1115"
    SURFACE = "#171A21"
    SURFACE_ELEVATED = "#1E222B"
    SURFACE_HOVER = "#252A34"
    SURFACE_ACTIVE = "#2A303C"

    # Borders & Dividers
    BORDER = "#262B36"
    BORDER_LIGHT = "#323946"
    BORDER_FOCUS = "#6366F1"

    # Brand / Primary Accents
    PRIMARY = "#6366F1"
    PRIMARY_HOVER = "#818CF8"
    PRIMARY_LIGHT = "#818CF8"
    PRIMARY_ACTIVE = "#4F46E5"
    PRIMARY_SUBTLE = "rgba(99, 102, 241, 0.15)"
    ACCENT = "#6366F1"
    ACCENT_LIGHT = "#818CF8"

    # Typography
    TEXT_PRIMARY = "#F5F7FA"
    TEXT_SECONDARY = "#9CA3AF"
    TEXT_MUTED = "#6B7280"
    TEXT_ON_PRIMARY = "#FFFFFF"

    # Semantic Status
    SUCCESS = "#22C55E"
    SUCCESS_SUBTLE = "rgba(34, 197, 94, 0.15)"
    DANGER = "#EF4444"
    DANGER_SUBTLE = "rgba(239, 68, 68, 0.15)"
    WARNING = "#F59E0B"
    WARNING_SUBTLE = "rgba(245, 158, 11, 0.15)"
    INFO = "#38BDF8"


class ThemeMetrics:
    RADIUS_SM = "6px"
    RADIUS_MD = "10px"
    RADIUS_LG = "14px"
    RADIUS_FULL = "9999px"

    FONT_FAMILY = '"Segoe UI", "Inter", -apple-system, BlinkMacSystemFont, "Roboto", sans-serif'


def get_font(size: int = 10, bold: bool = False, weight: int = None) -> QFont:
    """Returns a standardized QFont using the theme font stack."""
    font = QFont("Segoe UI", size)
    font.setStyleHint(QFont.SansSerif)
    if bold:
        font.setBold(True)
    elif weight is not None:
        font.setWeight(weight)
    return font


def get_app_stylesheet() -> str:
    """Generates the unified PeerFlow dark theme QSS stylesheet."""
    return f"""
    /* --- Base Application Styles --- */
    QMainWindow, QDialog, QWidget {{
        background-color: {ThemeColors.BG_DARK};
        color: {ThemeColors.TEXT_PRIMARY};
        font-family: {ThemeMetrics.FONT_FAMILY};
        font-size: 13px;
        selection-background-color: {ThemeColors.PRIMARY};
        selection-color: {ThemeColors.TEXT_ON_PRIMARY};
    }}

    /* --- Scroll Area & Bars --- */
    QScrollArea {{
        background-color: transparent;
        border: none;
    }}
    QScrollArea > QWidget > QWidget {{
        background-color: transparent;
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 0px;
    }}
    QScrollBar::handle:vertical {{
        background: {ThemeColors.BORDER_LIGHT};
        min-height: 24px;
        border-radius: 4px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {ThemeColors.TEXT_MUTED};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
        border: none;
        background: none;
    }}
    QScrollBar:horizontal {{
        background: transparent;
        height: 8px;
        margin: 0px;
    }}
    QScrollBar::handle:horizontal {{
        background: {ThemeColors.BORDER_LIGHT};
        min-width: 24px;
        border-radius: 4px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background: {ThemeColors.TEXT_MUTED};
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
        border: none;
        background: none;
    }}

    /* --- Inputs & Text Controls --- */
    QLineEdit, QTextEdit, QPlainTextEdit {{
        background-color: {ThemeColors.SURFACE};
        color: {ThemeColors.TEXT_PRIMARY};
        border: 1px solid {ThemeColors.BORDER};
        border-radius: {ThemeMetrics.RADIUS_SM};
        padding: 8px 12px;
        selection-background-color: {ThemeColors.PRIMARY};
        selection-color: {ThemeColors.TEXT_ON_PRIMARY};
    }}
    QLineEdit:hover, QTextEdit:hover, QPlainTextEdit:hover {{
        border: 1px solid {ThemeColors.BORDER_LIGHT};
        background-color: {ThemeColors.SURFACE_ELEVATED};
    }}
    QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
        border: 1px solid {ThemeColors.PRIMARY};
        background-color: {ThemeColors.SURFACE_ELEVATED};
    }}
    QLineEdit:disabled, QTextEdit:disabled, QPlainTextEdit:disabled {{
        background-color: {ThemeColors.BG_DARK};
        color: {ThemeColors.TEXT_MUTED};
        border: 1px solid {ThemeColors.BORDER};
    }}

    /* --- Buttons --- */
    QPushButton {{
        background-color: {ThemeColors.SURFACE_ELEVATED};
        color: {ThemeColors.TEXT_PRIMARY};
        border: 1px solid {ThemeColors.BORDER};
        border-radius: {ThemeMetrics.RADIUS_SM};
        padding: 8px 16px;
        font-weight: 600;
        min-height: 18px;
    }}
    QPushButton:hover {{
        background-color: {ThemeColors.SURFACE_HOVER};
        border: 1px solid {ThemeColors.BORDER_LIGHT};
        color: {ThemeColors.TEXT_PRIMARY};
    }}
    QPushButton:pressed {{
        background-color: {ThemeColors.SURFACE_ACTIVE};
    }}
    QPushButton:disabled {{
        background-color: {ThemeColors.SURFACE};
        color: {ThemeColors.TEXT_MUTED};
        border: 1px solid {ThemeColors.BORDER};
    }}

    /* Primary Button Variant (class or objectName match) */
    QPushButton[primary="true"], QPushButton#btn_Primary {{
        background-color: {ThemeColors.PRIMARY};
        color: {ThemeColors.TEXT_ON_PRIMARY};
        border: 1px solid {ThemeColors.PRIMARY};
    }}
    QPushButton[primary="true"]:hover, QPushButton#btn_Primary:hover {{
        background-color: {ThemeColors.PRIMARY_HOVER};
        border: 1px solid {ThemeColors.PRIMARY_HOVER};
    }}
    QPushButton[primary="true"]:pressed, QPushButton#btn_Primary:pressed {{
        background-color: {ThemeColors.PRIMARY_ACTIVE};
    }}

    /* Ghost / Subtle Button Variant */
    QPushButton[ghost="true"] {{
        background-color: transparent;
        border: none;
        color: {ThemeColors.TEXT_SECONDARY};
        padding: 6px 12px;
    }}
    QPushButton[ghost="true"]:hover {{
        background-color: {ThemeColors.SURFACE_HOVER};
        color: {ThemeColors.TEXT_PRIMARY};
    }}
    QPushButton[ghost="true"]:pressed {{
        background-color: {ThemeColors.SURFACE_ACTIVE};
    }}

    /* --- Lists, Trees, and Tables --- */
    QListWidget, QTreeWidget, QTableWidget {{
        background-color: {ThemeColors.SURFACE};
        border: 1px solid {ThemeColors.BORDER};
        border-radius: {ThemeMetrics.RADIUS_MD};
        padding: 6px;
        outline: none;
    }}
    QListWidget::item, QTreeWidget::item, QTableWidget::item {{
        padding: 8px 10px;
        border-radius: {ThemeMetrics.RADIUS_SM};
        color: {ThemeColors.TEXT_PRIMARY};
        margin: 2px 0px;
    }}
    QListWidget::item:hover, QTreeWidget::item:hover, QTableWidget::item:hover {{
        background-color: {ThemeColors.SURFACE_HOVER};
    }}
    QListWidget::item:selected, QTreeWidget::item:selected, QTableWidget::item:selected {{
        background-color: {ThemeColors.SURFACE_ACTIVE};
        color: {ThemeColors.TEXT_PRIMARY};
        border: 1px solid {ThemeColors.PRIMARY};
    }}

    QHeaderView::section {{
        background-color: {ThemeColors.SURFACE_ELEVATED};
        color: {ThemeColors.TEXT_SECONDARY};
        padding: 8px 12px;
        border: none;
        border-bottom: 1px solid {ThemeColors.BORDER};
        font-weight: 600;
        font-size: 12px;
    }}

    /* --- Progress Bar --- */
    QProgressBar {{
        background-color: {ThemeColors.SURFACE_ELEVATED};
        border: 1px solid {ThemeColors.BORDER};
        border-radius: {ThemeMetrics.RADIUS_SM};
        text-align: center;
        color: {ThemeColors.TEXT_PRIMARY};
        font-size: 11px;
        font-weight: 600;
        height: 16px;
    }}
    QProgressBar::chunk {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                    stop:0 {ThemeColors.PRIMARY}, stop:1 {ThemeColors.PRIMARY_HOVER});
        border-radius: 4px;
    }}

    /* --- Tooltips --- */
    QToolTip {{
        background-color: {ThemeColors.SURFACE_ELEVATED};
        color: {ThemeColors.TEXT_PRIMARY};
        border: 1px solid {ThemeColors.BORDER_LIGHT};
        border-radius: {ThemeMetrics.RADIUS_SM};
        padding: 6px 10px;
        font-size: 12px;
    }}

    /* --- Labels & Headings --- */
    QLabel {{
        color: {ThemeColors.TEXT_PRIMARY};
        background: transparent;
    }}
    QLabel[secondary="true"] {{
        color: {ThemeColors.TEXT_SECONDARY};
    }}
    QLabel[muted="true"] {{
        color: {ThemeColors.TEXT_MUTED};
        font-size: 12px;
    }}

    /* --- CheckBox --- */
    QCheckBox {{
        color: {ThemeColors.TEXT_PRIMARY};
        spacing: 8px;
    }}
    QCheckBox::indicator {{
        width: 18px;
        height: 18px;
        border-radius: 4px;
        border: 1px solid {ThemeColors.BORDER_LIGHT};
        background-color: {ThemeColors.SURFACE};
    }}
    QCheckBox::indicator:hover {{
        border: 1px solid {ThemeColors.PRIMARY};
    }}
    QCheckBox::indicator:checked {{
        background-color: {ThemeColors.PRIMARY};
        border: 1px solid {ThemeColors.PRIMARY};
    }}
    """
