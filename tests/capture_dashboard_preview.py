"""Screenshot capture utility for PeerFlow Dashboard verification."""

import sys
import time
from pathlib import Path

root_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root_dir / "src"))
sys.path.insert(0, str(root_dir / "src" / "client"))

from PyQt5.QtWidgets import QApplication, QMainWindow
from ui.theme import get_app_stylesheet
from ui.PeerFlowMainWindow import Ui_PeerFlowMainWindow
from utils.types import TransferStatus

app = QApplication([])
app.setStyleSheet(get_app_stylesheet())

win = QMainWindow()
win.user_settings = {
    "uname": "Alex",
    "server_ip": "192.168.1.105",
    "share_folder_path": str((root_dir / "src").resolve()),
    "downloads_folder_path": str((root_dir / "src").resolve()),
}

ui = Ui_PeerFlowMainWindow(win)
win.resize(1280, 840)
win.show()
for _ in range(5):
    app.processEvents()
    time.sleep(0.05)

artifact_dir = Path(r"C:\Users\lenovo\.gemini\antigravity-ide\brain\5bd7ae9d-70ec-45c7-9c8c-722033ac1188")

# 1. Fresh state
pix_empty = win.grab()
pix_empty.save(str(artifact_dir / "dashboard_fresh_state.png"))
print("Saved dashboard_fresh_state.png")

# 2. Populated state
now = time.time()
ui.update_online_status({
    "Alex": now,
    "Sarah_M": now - 1,
    "DevNode_01": now - 3,
    "Elena_K": now - 6,
    "BackupServer": now - 45,
})

ui.page_dashboard.update_transfers_data({
    Path("Machine_Learning_Handbook.pdf"): {
        "progress": 42 * 1024 * 1024,
        "total": 68 * 1024 * 1024,
        "status": TransferStatus.DOWNLOADING,
    },
    Path("Ubuntu_24_04_LTS.iso"): {
        "progress": 1850 * 1024 * 1024,
        "total": 4800 * 1024 * 1024,
        "status": TransferStatus.DOWNLOADING,
    },
})

ui.page_dashboard.add_activity_event("transfer", "Incoming download started", "Machine_Learning_Handbook.pdf")
ui.page_dashboard.add_activity_event("message", "Message from Sarah_M", "Shared the project slides with you.")
ui.page_dashboard.add_activity_event("peer", "Peer Elena_K joined network", "Discovered via heartbeat")

for _ in range(5):
    app.processEvents()
    time.sleep(0.05)

pix_populated = win.grab()
pix_populated.save(str(artifact_dir / "dashboard_populated_state.png"))
print("Saved dashboard_populated_state.png")
