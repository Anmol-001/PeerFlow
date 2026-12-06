"""Messages Page for PeerFlow with Real-Time P2P Chat."""

import time
from typing import Any, Dict, List, Optional

from PyQt5.QtCore import Qt, pyqtSignal, QSize, QEvent
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
    QScrollArea,
    QListWidget,
    QListWidgetItem,
    QTextEdit,
    QFrame,
    QSizePolicy,
)

from ui.icons import get_svg_icon, get_svg_pixmap
from ui.pages.base_page import BasePage
from ui.theme import ThemeColors, ThemeMetrics, get_font


class PeerItemWidget(QWidget):
    """Custom widget for a peer item in the conversation list."""

    def __init__(self, username: str, is_online: bool = True, last_message: str = "", parent=None):
        super().__init__(parent)
        self.username = username
        self.is_online = is_online
        self.last_message = last_message

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(12)

        # Avatar
        self.avatar_lbl = QLabel()
        self.avatar_lbl.setFixedSize(36, 36)
        self.avatar_lbl.setStyleSheet(f"""
            background-color: {ThemeColors.PRIMARY_SUBTLE};
            color: {ThemeColors.PRIMARY};
            border-radius: 18px;
            font-weight: bold;
        """)
        self.avatar_lbl.setAlignment(Qt.AlignCenter)
        self.avatar_lbl.setText(username[0].upper() if username else "?")
        layout.addWidget(self.avatar_lbl)

        # Details
        vbox = QVBoxLayout()
        vbox.setSpacing(2)

        # Username + Status dot
        top_hbox = QHBoxLayout()
        top_hbox.setSpacing(6)
        
        self.name_lbl = QLabel(username)
        self.name_lbl.setFont(get_font(10, bold=True))
        self.name_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY};")
        top_hbox.addWidget(self.name_lbl)

        self.status_dot = QLabel("●")
        self.status_dot.setFont(get_font(10))
        self._update_status_dot()
        top_hbox.addWidget(self.status_dot)
        top_hbox.addStretch()
        
        vbox.addLayout(top_hbox)

        self.msg_lbl = QLabel(last_message)
        self.msg_lbl.setFont(get_font(9))
        self.msg_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED};")
        # Keep on one line
        self.msg_lbl.setWordWrap(False)
        self.msg_lbl.setTextInteractionFlags(Qt.NoTextInteraction)
        
        fm = self.msg_lbl.fontMetrics()
        elided = fm.elidedText(last_message, Qt.ElideRight, 180)
        self.msg_lbl.setText(elided)

        vbox.addWidget(self.msg_lbl)
        layout.addLayout(vbox)

    def _update_status_dot(self):
        color = ThemeColors.SUCCESS if self.is_online else ThemeColors.DANGER
        self.status_dot.setStyleSheet(f"color: {color};")

    def update_data(self, is_online: bool, last_message: str = ""):
        self.is_online = is_online
        self._update_status_dot()
        if last_message:
            self.last_message = last_message
            fm = self.msg_lbl.fontMetrics()
            elided = fm.elidedText(last_message, Qt.ElideRight, 180)
            self.msg_lbl.setText(elided)


class MessageBubble(QFrame):
    """A chat bubble displaying a single message."""

    def __init__(self, content: str, is_outgoing: bool, sender: str = "", parent=None):
        super().__init__(parent)
        self.is_outgoing = is_outgoing

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        if not is_outgoing and sender:
            sender_lbl = QLabel(sender)
            sender_lbl.setFont(get_font(8, bold=True))
            sender_lbl.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED}; padding-left: 12px;")
            layout.addWidget(sender_lbl)

        bubble = QFrame()
        bg_color = ThemeColors.PRIMARY if is_outgoing else ThemeColors.SURFACE_ELEVATED
        text_color = "#FFFFFF" if is_outgoing else ThemeColors.TEXT_PRIMARY
        
        # Rounded corners based on direction
        br = ThemeMetrics.RADIUS_LG
        border_radius = f"{br} {br} 0px {br}" if is_outgoing else f"{br} {br} {br} 0px"
        
        bubble.setStyleSheet(f"""
            background-color: {bg_color};
            color: {text_color};
            border-radius: {border_radius};
            padding: 10px 14px;
        """)
        
        bubble_layout = QVBoxLayout(bubble)
        bubble_layout.setContentsMargins(0, 0, 0, 0)
        
        msg_lbl = QLabel(content)
        msg_lbl.setFont(get_font(10))
        msg_lbl.setWordWrap(True)
        msg_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        bubble_layout.addWidget(msg_lbl)

        # Horizontal alignment of the bubble
        hbox = QHBoxLayout()
        hbox.setContentsMargins(0, 0, 0, 0)
        
        if is_outgoing:
            hbox.addStretch()
            hbox.addWidget(bubble)
        else:
            hbox.addWidget(bubble)
            hbox.addStretch()

        layout.addLayout(hbox)


class ComposerTextEdit(QTextEdit):
    """Text edit for composing messages, overriding Enter key to send."""

    send_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFont(get_font(10))
        self.setStyleSheet(f"""
            QTextEdit {{
                background-color: {ThemeColors.BG_DARK};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_MD};
                color: {ThemeColors.TEXT_PRIMARY};
                padding: 10px;
            }}
            QTextEdit:focus {{
                border: 1px solid {ThemeColors.PRIMARY};
            }}
        """)
        self.setPlaceholderText("Type a message...")
        self.setFixedHeight(50)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setAcceptRichText(False)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Return or event.key() == Qt.Key_Enter:
            if event.modifiers() == Qt.ShiftModifier:
                super().keyPressEvent(event)
            else:
                self._emit_send()
        else:
            super().keyPressEvent(event)

    def _emit_send(self):
        text = self.toPlainText().strip()
        if text:
            self.send_requested.emit(text)


class MessagesPage(BasePage):
    """Messages page providing a modern two-column peer-to-peer chat layout."""

    send_requested = pyqtSignal(str, str) # peer_username, content

    def __init__(self, parent=None):
        super().__init__(parent)
        self.peers: Dict[str, bool] = {} # username -> is_online
        self.messages_store: Dict[str, List[Dict[str, str]]] = {} # username -> list of msg dicts
        self.active_peer: Optional[str] = None
        self._build_page()

    def _build_page(self):
        # Two-column layout container
        self.split_layout = QHBoxLayout()
        self.split_layout.setSpacing(16)
        
        # LEFT COLUMN: Peer List
        self._build_peer_list()
        
        # RIGHT COLUMN: Active Chat
        self._build_active_chat()

        self.content_layout.addLayout(self.split_layout, stretch=1)

    def _build_peer_list(self):
        left_panel = QFrame()
        left_panel.setFixedWidth(280)
        left_panel.setStyleSheet(f"""
            QFrame {{
                background-color: {ThemeColors.SURFACE};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_MD};
            }}
        """)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(0)

        header = QLabel("Conversations")
        header.setFont(get_font(12, bold=True))
        header.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY}; padding: 16px;")
        left_layout.addWidget(header)

        # Peer List Widget
        self.peer_list = QListWidget()
        self.peer_list.setStyleSheet(f"""
            QListWidget {{
                border: none;
                background-color: transparent;
                outline: none;
            }}
            QListWidget::item {{
                border-bottom: 1px solid {ThemeColors.BORDER};
            }}
            QListWidget::item:selected {{
                background-color: {ThemeColors.SURFACE_ELEVATED};
            }}
            QListWidget::item:hover {{
                background-color: {ThemeColors.SURFACE_ELEVATED};
            }}
        """)
        self.peer_list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.peer_list.currentItemChanged.connect(self._on_peer_selected)
        left_layout.addWidget(self.peer_list)

        self.split_layout.addWidget(left_panel)

    def _build_active_chat(self):
        self.right_panel = QFrame()
        self.right_panel.setStyleSheet(f"""
            QFrame {{
                background-color: {ThemeColors.SURFACE};
                border: 1px solid {ThemeColors.BORDER};
                border-radius: {ThemeMetrics.RADIUS_MD};
            }}
        """)
        self.right_layout = QVBoxLayout(self.right_panel)
        self.right_layout.setContentsMargins(0, 0, 0, 0)
        self.right_layout.setSpacing(0)

        # --- Active Chat Header ---
        self.chat_header = QFrame()
        self.chat_header.setStyleSheet(f"border-bottom: 1px solid {ThemeColors.BORDER};")
        header_layout = QHBoxLayout(self.chat_header)
        header_layout.setContentsMargins(20, 16, 20, 16)
        header_layout.setSpacing(12)

        self.active_avatar = QLabel("?")
        self.active_avatar.setFixedSize(40, 40)
        self.active_avatar.setAlignment(Qt.AlignCenter)
        self.active_avatar.setStyleSheet(f"""
            background-color: {ThemeColors.PRIMARY_SUBTLE};
            color: {ThemeColors.PRIMARY};
            border-radius: 20px;
            font-size: 16px;
            font-weight: bold;
            border: none;
        """)
        header_layout.addWidget(self.active_avatar)

        title_vbox = QVBoxLayout()
        title_vbox.setSpacing(2)
        
        self.active_name = QLabel("Select a peer")
        self.active_name.setFont(get_font(12, bold=True))
        self.active_name.setStyleSheet(f"color: {ThemeColors.TEXT_PRIMARY}; border: none;")
        title_vbox.addWidget(self.active_name)

        self.active_status = QLabel("Offline")
        self.active_status.setFont(get_font(9))
        self.active_status.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED}; border: none;")
        title_vbox.addWidget(self.active_status)
        
        header_layout.addLayout(title_vbox)
        header_layout.addStretch()
        self.right_layout.addWidget(self.chat_header)

        # --- Chat History Area ---
        self.chat_scroll = QScrollArea()
        self.chat_scroll.setWidgetResizable(True)
        self.chat_scroll.setStyleSheet(f"""
            QScrollArea {{
                border: none;
                background-color: transparent;
            }}
            QScrollBar:vertical {{
                background: transparent;
                width: 8px;
                margin: 0px;
            }}
            QScrollBar::handle:vertical {{
                background: {ThemeColors.BORDER};
                min-height: 20px;
                border-radius: 4px;
            }}
        """)
        
        self.chat_content = QWidget()
        self.chat_content.setStyleSheet("background-color: transparent;")
        self.chat_messages_layout = QVBoxLayout(self.chat_content)
        self.chat_messages_layout.setContentsMargins(20, 20, 20, 20)
        self.chat_messages_layout.setSpacing(16)
        self.chat_messages_layout.addStretch()
        
        self.chat_scroll.setWidget(self.chat_content)
        self.right_layout.addWidget(self.chat_scroll, stretch=1)

        # --- Composer Area ---
        self.composer_area = QFrame()
        self.composer_area.setStyleSheet(f"border-top: 1px solid {ThemeColors.BORDER};")
        composer_layout = QHBoxLayout(self.composer_area)
        composer_layout.setContentsMargins(16, 16, 16, 16)
        composer_layout.setSpacing(12)

        self.composer_input = ComposerTextEdit()
        self.composer_input.send_requested.connect(self._on_send_clicked)
        composer_layout.addWidget(self.composer_input, stretch=1)

        self.btn_send = QPushButton()
        self.btn_send.setIcon(get_svg_icon("send", ThemeColors.BG_DARK, ThemeColors.BG_DARK))
        self.btn_send.setFixedSize(50, 50)
        self.btn_send.setStyleSheet(f"""
            QPushButton {{
                background-color: {ThemeColors.PRIMARY};
                border-radius: {ThemeMetrics.RADIUS_MD};
                border: none;
            }}
            QPushButton:hover {{
                background-color: {ThemeColors.PRIMARY_HOVER};
            }}
            QPushButton:disabled {{
                background-color: {ThemeColors.SURFACE_ELEVATED};
            }}
        """)
        self.btn_send.clicked.connect(lambda: self.composer_input._emit_send())
        composer_layout.addWidget(self.btn_send)
        
        self.right_layout.addWidget(self.composer_area)
        self.split_layout.addWidget(self.right_panel, stretch=1)

        # --- Empty States Overlays ---
        self._build_empty_states()
        
        self._update_visibility()

    def _build_empty_states(self):
        self.empty_box = QWidget(self.right_panel)
        empty_layout = QVBoxLayout(self.empty_box)
        empty_layout.setAlignment(Qt.AlignCenter)
        
        self.empty_icon = QLabel()
        self.empty_icon.setPixmap(get_svg_pixmap("messages", color=ThemeColors.TEXT_MUTED, size=48))
        self.empty_icon.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(self.empty_icon)

        self.empty_title = QLabel("Select a peer to chat")
        self.empty_title.setFont(get_font(12, bold=True))
        self.empty_title.setStyleSheet(f"color: {ThemeColors.TEXT_SECONDARY};")
        self.empty_title.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(self.empty_title)

        self.empty_sub = QLabel("Choose someone from your network to start a conversation.")
        self.empty_sub.setFont(get_font(9))
        self.empty_sub.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED};")
        self.empty_sub.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(self.empty_sub)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "empty_box"):
            self.empty_box.resize(self.right_panel.size())

    def _update_visibility(self):
        if not self.peers:
            self.empty_icon.setPixmap(get_svg_pixmap("network", color=ThemeColors.TEXT_MUTED, size=48))
            self.empty_title.setText("No peers available")
            self.empty_sub.setText("Connect to the PeerFlow network to start messaging.")
            self.chat_header.hide()
            self.chat_scroll.hide()
            self.composer_area.hide()
            self.empty_box.show()
        elif not self.active_peer:
            self.empty_icon.setPixmap(get_svg_pixmap("messages", color=ThemeColors.TEXT_MUTED, size=48))
            self.empty_title.setText("Select a peer to chat")
            self.empty_sub.setText("Choose someone from your network to start a conversation.")
            self.chat_header.hide()
            self.chat_scroll.hide()
            self.composer_area.hide()
            self.empty_box.show()
        else:
            self.empty_box.hide()
            self.chat_header.show()
            self.chat_scroll.show()
            self.composer_area.show()

    def update_peers(self, peers: Dict[str, bool]):
        """Updates the list of peers. peers is dict: username -> is_online."""
        self.peers = peers
        
        # Save current selection
        selected = self.active_peer
        restore_item = None

        # Rebuilding the list must not count as the user changing conversation: clear() would otherwise fire
        # currentItemChanged(None) and close the open chat on every heartbeat (every few seconds).
        self.peer_list.blockSignals(True)
        self.peer_list.clear()
        
        for uname, is_online in peers.items():
            msgs = self.messages_store.get(uname, [])
            last_msg = msgs[-1]["content"] if msgs else ""
            
            item = QListWidgetItem(self.peer_list)
            widget = PeerItemWidget(uname, is_online, last_msg)
            item.setSizeHint(widget.sizeHint())
            self.peer_list.addItem(item)
            self.peer_list.setItemWidget(item, widget)
            item.setData(Qt.UserRole, uname)
            
            if uname == selected:
                restore_item = item

        if restore_item is not None:
            self.peer_list.setCurrentItem(restore_item)
        else:
            # The selected peer is no longer listed
            self.active_peer = None
        self.peer_list.blockSignals(False)

        self._update_visibility()
        if self.active_peer:
            self._update_header_status()

    def _on_peer_selected(self, current: QListWidgetItem, previous: QListWidgetItem):
        if not current:
            self.active_peer = None
            self._update_visibility()
            return
            
        uname = current.data(Qt.UserRole)
        self.active_peer = uname
        self.active_name.setText(uname)
        self.active_avatar.setText(uname[0].upper())
        
        self._update_header_status()
        self._update_visibility()
        self.render_chat_history()

    def _update_header_status(self):
        if not self.active_peer:
            return
        is_online = self.peers.get(self.active_peer, False)
        if is_online:
            self.active_status.setText("● Online")
            self.active_status.setStyleSheet(f"color: {ThemeColors.SUCCESS}; border: none;")
            self.composer_input.setEnabled(True)
            self.btn_send.setEnabled(True)
            self.composer_input.setPlaceholderText("Type a message...")
        else:
            self.active_status.setText("● Offline")
            self.active_status.setStyleSheet(f"color: {ThemeColors.TEXT_MUTED}; border: none;")
            self.composer_input.setEnabled(False)
            self.btn_send.setEnabled(False)
            self.composer_input.setPlaceholderText("This peer is currently unavailable.")

    def render_chat_history(self):
        if not self.active_peer:
            return
            
        # Clear layout
        while self.chat_messages_layout.count() > 1: # Keep the stretch
            item = self.chat_messages_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
                
        msgs = self.messages_store.get(self.active_peer, [])
        for msg in msgs:
            self._add_message_bubble(msg)
            
        self._scroll_to_bottom()

    def _add_message_bubble(self, msg: Dict[str, str]):
        # Check if outgoing
        is_outgoing = msg["sender"] != self.active_peer
        bubble = MessageBubble(msg["content"], is_outgoing, sender=msg["sender"])
        self.chat_messages_layout.insertWidget(self.chat_messages_layout.count() - 1, bubble)

    def _scroll_to_bottom(self):
        # Allow UI to process adding widgets before scrolling
        self.chat_scroll.verticalScrollBar().setValue(
            self.chat_scroll.verticalScrollBar().maximum()
        )
        
    def add_message(self, peer: str, sender: str, content: str):
        """Adds a message to the store and updates UI if active."""
        if peer not in self.messages_store:
            self.messages_store[peer] = []
        self.messages_store[peer].append({"sender": sender, "content": content})
        
        # Update peer list snippet
        for i in range(self.peer_list.count()):
            item = self.peer_list.item(i)
            if item.data(Qt.UserRole) == peer:
                widget: PeerItemWidget = self.peer_list.itemWidget(item)
                widget.update_data(self.peers.get(peer, False), content)
                break
                
        if self.active_peer == peer:
            self._add_message_bubble({"sender": sender, "content": content})
            # Qt requires a tiny delay for geometry updates before scrolling to max
            from PyQt5.QtCore import QTimer
            QTimer.singleShot(50, self._scroll_to_bottom)
            
    def _on_send_clicked(self, text: str):
        if not self.active_peer or not self.peers.get(self.active_peer, False):
            return
            
        self.composer_input.clear()
        self.send_requested.emit(self.active_peer, text)

