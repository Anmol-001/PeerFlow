"""Script to generate screenshots of NetworkPage states."""

import os
import sys
from pathlib import Path
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QPixmap

# Ensure paths
root_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root_dir))
src_dir = root_dir / "src"
client_dir = src_dir / "client"
sys.path.insert(0, str(src_dir))
sys.path.insert(0, str(client_dir))

from client.ui.pages.network_page import NetworkPage

app = QApplication(sys.argv)
page = NetworkPage()
page.setFixedSize(900, 600)
page.show()

output_dir = root_dir / "screenshots"
output_dir.mkdir(exist_ok=True)

# 1. Offline State
page.set_connection_state(False, "")
app.processEvents()
pixmap = page.grab()
pixmap.save(str(output_dir / "network_offline_state.png"))

# 2. Connected Empty State
page.set_connection_state(True, "192.168.1.100")
page.update_peers({}, {})
app.processEvents()
pixmap = page.grab()
pixmap.save(str(output_dir / "network_empty_state.png"))

# 3. Active Network State
page.update_peers({"alice": 1600000000, "bob": 1600000010, "charlie": 1600000020}, {"alice": "10.0.0.2", "bob": "10.0.0.3"})
page.update_shared_files_data(452, 230000, "")
page.update_transfers_data({"a": {"progress": 50.0}}, {})
app.processEvents()
pixmap = page.grab()
pixmap.save(str(output_dir / "network_active_state.png"))

# 4. Search Filtered
page.search_input.setText("ali")
app.processEvents()
pixmap = page.grab()
pixmap.save(str(output_dir / "network_filtered_state.png"))

page.close()
print("Screenshots captured successfully.")
