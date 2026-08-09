"""Renders screenshots of MessagesPage in various states for visual verification."""

import os
import sys
import time
from pathlib import Path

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
from client.ui.pages.messages_page import MessagesPage


def capture_widget(widget, filename):
    QApplication.processEvents()
    time.sleep(0.5)
    pixmap = widget.grab()
    
    # Save to the artifacts directory of the current conversation
    artifacts_dir = Path(r"C:\Users\lenovo\.gemini\antigravity-ide\brain\5bd7ae9d-70ec-45c7-9c8c-722033ac1188")
    pixmap.save(str(artifacts_dir / filename))
    print(f"Saved {filename}")

def main():
    app = QApplication.instance()
    if not app:
        app = QApplication(sys.argv)
        
    page = MessagesPage()
    page.resize(1050, 680)
    page.show()
    
    # 1. Network Empty State
    page.update_peers({})
    capture_widget(page, "messages_network_empty_state.png")
    
    # 2. Select Peer Empty State
    page.update_peers({"david": True, "elena": False})
    capture_widget(page, "messages_select_peer_empty_state.png")
    
    # 3. Active Chat State
    # Simulate selecting david
    item = page.peer_list.item(0)
    page.peer_list.setCurrentItem(item)
    
    # Add some messages
    page.add_message("david", "david", "Hey! The new PeerFlow update looks amazing. Did you check out the transfers center?")
    time.sleep(0.1)
    page.add_message("david", "me", "Yeah, I just downloaded a huge dataset and it grouped all the directory chunks perfectly.")
    time.sleep(0.1)
    page.add_message("david", "david", "Awesome. I'm going to send you the rest of the research papers now.")
    
    # Simulate selecting elena (Offline)
    item_elena = page.peer_list.item(1)
    page.peer_list.setCurrentItem(item_elena)
    page.add_message("elena", "me", "Are you online?")
    
    capture_widget(page, "messages_offline_chat_state.png")
    
    # Back to david
    page.peer_list.setCurrentItem(item)
    capture_widget(page, "messages_active_chat_state.png")

if __name__ == "__main__":
    main()
