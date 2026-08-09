# Imports (standard libraries)
import json
import logging
from pathlib import Path

# Imports (PyPI)
from PyQt5.QtCore import QCoreApplication, QMetaObject, Qt
from PyQt5.QtGui import QFont, QIcon
from PyQt5.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy, QSpacerItem, 
    QVBoxLayout, QWidget, QStackedWidget, QApplication
)

# Imports (utilities)
from utils.constants import USER_SETTINGS_PATH, SHARE_FOLDER_PATH, RECV_FOLDER_PATH
from ui.PeerFlowMainWindow import Ui_PeerFlowMainWindow

# Logging configuration
logging.basicConfig(level=logging.DEBUG)


class Ui_StartWindow(QWidget):
    """The startup wizard for PeerFlow (Username -> Server IP)."""

    def __init__(self, MainWindow):
        super(Ui_StartWindow, self).__init__()
        self.MainWindow = MainWindow
        self.setupUi(MainWindow)

    def setupUi(self, MainWindow) -> None:
        if not MainWindow.objectName():
            MainWindow.setObjectName("StartWindow")
        MainWindow.resize(480, 380)
        self.centralwidget = QWidget(MainWindow)
        self.centralwidget.setObjectName("centralwidget")

        self.main_layout = QVBoxLayout(self.centralwidget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)

        # Content Stack
        self.stack = QStackedWidget(self.centralwidget)
        self.main_layout.addWidget(self.stack)

        # Step 1: Username
        self.page_username = QWidget()
        layout_u = QVBoxLayout(self.page_username)
        layout_u.setContentsMargins(36, 36, 36, 36)
        layout_u.setSpacing(16)
        layout_u.setAlignment(Qt.AlignCenter)

        title_u = QLabel("Welcome to PeerFlow", self.page_username)
        title_u.setFont(QFont("Segoe UI", 16, QFont.Bold))
        title_u.setStyleSheet("color: #F5F7FA; font-weight: 700;")
        title_u.setAlignment(Qt.AlignCenter)
        layout_u.addWidget(title_u)

        sub_u = QLabel("Connect with peers and share\nfiles across your network.", self.page_username)
        sub_u.setFont(QFont("Segoe UI", 9))
        sub_u.setStyleSheet("color: #9CA3AF; margin-bottom: 8px;")
        sub_u.setAlignment(Qt.AlignCenter)
        layout_u.addWidget(sub_u)

        lbl_u = QLabel("Username", self.page_username)
        lbl_u.setFont(QFont("Segoe UI", 9, QFont.Bold))
        lbl_u.setStyleSheet("color: #D1D5DB;")
        layout_u.addWidget(lbl_u)

        self.txt_username = QLineEdit(self.page_username)
        self.txt_username.setFixedHeight(40)
        self.txt_username.setPlaceholderText("Enter your username")
        self.txt_username.returnPressed.connect(self.on_continue)
        layout_u.addWidget(self.txt_username)
        
        self.lbl_error_u = QLabel("", self.page_username)
        self.lbl_error_u.setStyleSheet("color: #F87171; font-size: 12px;")
        self.lbl_error_u.setAlignment(Qt.AlignCenter)
        layout_u.addWidget(self.lbl_error_u)

        self.btn_continue = QPushButton("Continue →", self.page_username)
        self.btn_continue.setProperty("primary", True)
        self.btn_continue.setFixedHeight(40)
        self.btn_continue.setCursor(Qt.PointingHandCursor)
        self.btn_continue.clicked.connect(self.on_continue)
        layout_u.addWidget(self.btn_continue)
        
        self.stack.addWidget(self.page_username)

        # Step 2: Server IP
        self.page_server = QWidget()
        layout_s = QVBoxLayout(self.page_server)
        layout_s.setContentsMargins(36, 36, 36, 36)
        layout_s.setSpacing(16)
        layout_s.setAlignment(Qt.AlignCenter)

        title_s = QLabel("Connect to PeerFlow", self.page_server)
        title_s.setFont(QFont("Segoe UI", 16, QFont.Bold))
        title_s.setStyleSheet("color: #F5F7FA; font-weight: 700;")
        title_s.setAlignment(Qt.AlignCenter)
        layout_s.addWidget(title_s)

        sub_s = QLabel("Enter the IP address of the\nPeerFlow server.", self.page_server)
        sub_s.setFont(QFont("Segoe UI", 9))
        sub_s.setStyleSheet("color: #9CA3AF; margin-bottom: 8px;")
        sub_s.setAlignment(Qt.AlignCenter)
        layout_s.addWidget(sub_s)

        lbl_s = QLabel("Server IP Address", self.page_server)
        lbl_s.setFont(QFont("Segoe UI", 9, QFont.Bold))
        lbl_s.setStyleSheet("color: #D1D5DB;")
        layout_s.addWidget(lbl_s)

        self.txt_server = QLineEdit(self.page_server)
        self.txt_server.setFixedHeight(40)
        self.txt_server.setPlaceholderText("e.g. 192.168.1.106")
        self.txt_server.returnPressed.connect(self.on_connect)
        layout_s.addWidget(self.txt_server)
        
        self.lbl_error_s = QLabel("", self.page_server)
        self.lbl_error_s.setStyleSheet("color: #F87171; font-size: 12px;")
        self.lbl_error_s.setAlignment(Qt.AlignCenter)
        self.lbl_error_s.setWordWrap(True)
        layout_s.addWidget(self.lbl_error_s)

        btn_layout = QHBoxLayout()
        self.btn_back = QPushButton("← Back", self.page_server)
        self.btn_back.setFixedHeight(40)
        self.btn_back.setCursor(Qt.PointingHandCursor)
        self.btn_back.clicked.connect(self.on_back)
        btn_layout.addWidget(self.btn_back)
        
        self.btn_connect = QPushButton("Connect →", self.page_server)
        self.btn_connect.setProperty("primary", True)
        self.btn_connect.setFixedHeight(40)
        self.btn_connect.setCursor(Qt.PointingHandCursor)
        self.btn_connect.clicked.connect(self.on_connect)
        btn_layout.addWidget(self.btn_connect)
        
        layout_s.addLayout(btn_layout)
        self.stack.addWidget(self.page_server)

        # Pre-fill data if available
        self.MainWindow.user_settings = getattr(self.MainWindow, "user_settings", {})
        if self.MainWindow.user_settings.get("uname"):
            self.txt_username.setText(self.MainWindow.user_settings["uname"])
        if self.MainWindow.user_settings.get("server_ip"):
            self.txt_server.setText(self.MainWindow.user_settings["server_ip"])

        MainWindow.setCentralWidget(self.centralwidget)
        MainWindow.setWindowTitle("Welcome to PeerFlow")

    def on_continue(self) -> None:
        uname = self.txt_username.text().strip()
        if not uname:
            self.lbl_error_u.setText("Please enter a username.")
            return
        
        self.lbl_error_u.setText("")
        self.MainWindow.user_settings["uname"] = uname
        self.stack.setCurrentIndex(1)
        self.txt_server.setFocus()

    def on_back(self) -> None:
        self.lbl_error_s.setText("")
        self.stack.setCurrentIndex(0)
        self.txt_username.setFocus()

    def on_connect(self) -> None:
        server_ip = self.txt_server.text().strip()
        if not server_ip:
            self.lbl_error_s.setText("Please enter a server IP.")
            return
            
        self.lbl_error_s.setText("")
        self.btn_connect.setText("Connecting...")
        self.btn_connect.setEnabled(False)
        self.btn_back.setEnabled(False)
        self.txt_server.setEnabled(False)
        QApplication.processEvents()
        
        self.MainWindow.user_settings["server_ip"] = server_ip
        if "share_folder_path" not in self.MainWindow.user_settings:
            self.MainWindow.user_settings["share_folder_path"] = str(SHARE_FOLDER_PATH)
        if "downloads_folder_path" not in self.MainWindow.user_settings:
            self.MainWindow.user_settings["downloads_folder_path"] = str(RECV_FOLDER_PATH)

        try:
            with USER_SETTINGS_PATH.open(mode="w") as user_settings_file:
                json.dump(self.MainWindow.user_settings, user_settings_file, indent=4, sort_keys=True)
        except Exception as e:
            logging.error(f"Could not save User Config: {e}")

        # Attempt to launch Main Window which connects to server
        pf_window = Ui_PeerFlowMainWindow(self.MainWindow)
        
        if pf_window.is_connected:
            # Success - the UI is already updated by Ui_PeerFlowMainWindow
            pass
        else:
            # Failure - revert to Startup Window and show error
            self.MainWindow.setCentralWidget(self.centralwidget)
            self.lbl_error_s.setText("Unable to connect to the PeerFlow server.\nCheck the IP address and make sure the server is running.")
            self.btn_connect.setText("Connect →")
            self.btn_connect.setEnabled(True)
            self.btn_back.setEnabled(True)
            self.txt_server.setEnabled(True)
