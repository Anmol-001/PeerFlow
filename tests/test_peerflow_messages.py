"""Automated Verification Suite for PeerFlow Real-Time P2P Messages (Sprint 5)."""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

# Ensure paths
root_dir = Path(__file__).resolve().parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))
src_dir = root_dir / "src"
client_dir = src_dir / "client"
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))
if str(client_dir) not in sys.path:
    sys.path.insert(0, str(client_dir))

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt

from client.ui.pages.messages_page import MessagesPage, MessageBubble, PeerItemWidget, ComposerTextEdit

# Initialize QApplication for tests
app = QApplication.instance()
if not app:
    app = QApplication(sys.argv)


class TestPeerFlowMessagesPage(unittest.TestCase):
    def setUp(self):
        self.page = MessagesPage()

    def test_messages_page_initialization(self):
        """Verify the two-column layout and components initialize."""
        self.assertIsNotNone(self.page.peer_list)
        self.assertIsNotNone(self.page.chat_scroll)
        self.assertIsNotNone(self.page.composer_input)
        self.assertIsNotNone(self.page.btn_send)

    def test_empty_states_rendering(self):
        """Verify the empty states are handled correctly when no peers or no selected peer."""
        self.page.update_peers({})
        # Should show network icon when no peers
        self.assertEqual(self.page.empty_title.text(), "No peers available")
        self.assertTrue(self.page.chat_header.isHidden())
        self.assertFalse(self.page.empty_box.isHidden())

        self.page.update_peers({"testuser": True})
        # Should show select a peer state
        self.assertEqual(self.page.empty_title.text(), "Select a peer to chat")
        self.assertTrue(self.page.chat_header.isHidden())
        self.assertFalse(self.page.empty_box.isHidden())

    def test_peer_list_and_selection(self):
        """Verify peers populate the list and selecting one opens the chat."""
        self.page.update_peers({"alice": True, "bob": False})
        
        self.assertEqual(self.page.peer_list.count(), 2)
        
        item = self.page.peer_list.item(0)
        self.assertEqual(item.data(Qt.UserRole), "alice")
        
        # Select alice
        self.page.peer_list.setCurrentItem(item)
        
        self.assertEqual(self.page.active_peer, "alice")
        self.assertEqual(self.page.active_name.text(), "alice")
        self.assertEqual(self.page.active_status.text(), "● Online")
        self.assertFalse(self.page.chat_header.isHidden())
        self.assertTrue(self.page.empty_box.isHidden())
        
        # Select bob
        item2 = self.page.peer_list.item(1)
        self.page.peer_list.setCurrentItem(item2)
        
        self.assertEqual(self.page.active_peer, "bob")
        self.assertEqual(self.page.active_name.text(), "bob")
        self.assertEqual(self.page.active_status.text(), "● Offline")
        self.assertFalse(self.page.composer_input.isEnabled())
        self.assertFalse(self.page.btn_send.isEnabled())

    def test_open_chat_survives_peer_list_refresh(self):
        """The heartbeat refreshes the peer list every few seconds; the open conversation must stay open."""
        self.page.update_peers({"alice": True, "bob": True})
        self.page.peer_list.setCurrentItem(self.page.peer_list.item(1))
        self.assertEqual(self.page.active_peer, "bob")

        # Heartbeat refresh: bob goes offline, a new peer appears
        self.page.update_peers({"alice": True, "bob": False, "carol": True})

        self.assertEqual(self.page.active_peer, "bob")
        self.assertEqual(self.page.peer_list.currentItem().data(Qt.UserRole), "bob")
        self.assertFalse(self.page.chat_header.isHidden())
        self.assertTrue(self.page.empty_box.isHidden())
        self.assertEqual(self.page.active_status.text(), "● Offline")

        # If the open peer disappears from the list entirely, fall back to the empty state
        self.page.update_peers({"alice": True})
        self.assertIsNone(self.page.active_peer)
        self.assertFalse(self.page.empty_box.isHidden())

    def test_incoming_outgoing_message_bubbles(self):
        """Verify message bubbles are created correctly."""
        self.page.update_peers({"charlie": True})
        self.page.peer_list.setCurrentItem(self.page.peer_list.item(0))
        
        # Add incoming message
        self.page.add_message("charlie", "charlie", "Hello there!")
        # Add outgoing message
        self.page.add_message("charlie", "me", "Hi Charlie!")
        
        # Verify store
        self.assertEqual(len(self.page.messages_store["charlie"]), 2)
        
        # Verify UI
        # Check layout count (includes stretch)
        count = self.page.chat_messages_layout.count()
        self.assertGreaterEqual(count, 3)

    def test_composer_empty_message_handling(self):
        """Verify sending an empty message does not emit."""
        self.page.update_peers({"david": True})
        self.page.peer_list.setCurrentItem(self.page.peer_list.item(0))
        
        emitted_args = []
        self.page.send_requested.connect(lambda p, m: emitted_args.append((p, m)))
        
        # Empty text
        self.page.composer_input.setPlainText("   ")
        self.page.composer_input._emit_send()
        
        self.assertEqual(len(emitted_args), 0)
        
        # Valid text
        self.page.composer_input.setPlainText("Valid message")
        self.page.composer_input._emit_send()
        
        self.assertEqual(len(emitted_args), 1)
        self.assertEqual(emitted_args[0], ("david", "Valid message"))
        
        # Should clear after send
        self.assertEqual(self.page.composer_input.toPlainText(), "")


if __name__ == "__main__":
    unittest.main()
