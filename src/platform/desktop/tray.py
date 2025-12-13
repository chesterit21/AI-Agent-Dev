"""
tray.py
System Tray Icon + Context Menu (Event-driven)
"""

from PySide6 import QtWidgets, QtGui, QtCore
from .bridge import AgentBridge


class TrayManager(QtCore.QObject):
    def __init__(self, app, window, api_port=8001):
        super().__init__()
        self.app = app
        self.window = window
        self.api_url = f"http://127.0.0.1:{api_port}"
        self.bridge = AgentBridge(api_url=self.api_url)

        # Setup Tray
        self.tray = QtWidgets.QSystemTrayIcon(QtGui.QIcon.fromTheme("applications-system"))
        self.tray.setToolTip("Agent Router")

        # Menu
        self.menu = QtWidgets.QMenu()
        self.action_show = self.menu.addAction("Show")
        self.action_hide = self.menu.addAction("Hide")
        self.menu.addSeparator()
        self.action_refresh = self.menu.addAction("Refresh Agents")
        self.action_settings = self.menu.addAction("Settings")
        self.menu.addSeparator()
        self.action_exit = self.menu.addAction("Exit")

        self.tray.setContextMenu(self.menu)
        self.tray.show()

        # Connect actions
        self.action_show.triggered.connect(self.show_window)
        self.action_hide.triggered.connect(self.hide_window)
        self.action_refresh.triggered.connect(self.refresh_agents)
        self.action_settings.triggered.connect(self.open_settings)
        self.action_exit.triggered.connect(self.exit_app)

        self.tray.activated.connect(self.on_tray_activated)

        # Timer event-driven (sementara polling ping, nanti bisa WebSocket)
        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.poll_status)
        self.timer.start(3000)  # cek tiap 3 detik

    # ---------- Actions ----------
    def show_window(self):
        self.window.show()
        self.window.raise_()
        if hasattr(self.window, "mini_status"):
            self.window.mini_status.hide()

    def hide_window(self):
        self.window.hide()
        if hasattr(self.window, "mini_status"):
            self.window.mini_status.show()

    def refresh_agents(self):
        if hasattr(self.window, "load_agents"):
            self.window.load_agents()
        self.tray.showMessage("Agent Router", "Agents refreshed ✅", QtGui.QIcon(), 2000)

    def open_settings(self):
        self.tray.showMessage("Settings", "Settings window not implemented yet ⚙️", QtGui.QIcon(), 2000)

    def exit_app(self):
        self.tray.hide()
        self.app.quit()

    def on_tray_activated(self, reason):
        if reason == QtWidgets.QSystemTrayIcon.DoubleClick:
            if self.window.isVisible():
                self.hide_window()
            else:
                self.show_window()

    # ---------- Event-driven polling ----------
    def poll_status(self):
        status = self.bridge.ping()
        if status.get("status") == "ok":
            self.tray.setToolTip("Agent Router ✅ Online")
        else:
            self.tray.setToolTip("Agent Router ❌ Offline")
            self.tray.showMessage("Agent Router", "Backend Offline ❌", QtGui.QIcon(), 2000)
