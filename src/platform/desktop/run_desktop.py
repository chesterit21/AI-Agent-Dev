"""
run_desktop.py
Final Desktop App (PySide6) v3
- FloatingWidget utama
- MiniStatusWindow muncul saat minimize
- Tray sinkron show/hide
- Theme toggle + toast animasi
"""

import sys
import threading
import time
import signal
import socket
from .tray import TrayManager
# Backend FastAPI
FASTAPI_MODULE = "src.platform.main:app"
FASTAPI_HOST = "127.0.0.1"

def find_available_port(host, start_port, max_ports=10):
    """Cari port TCP yang tersedia."""
    for port in range(start_port, start_port + max_ports):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind((host, port))
                return port
        except OSError:
            print(f"Port {port} is in use, trying next...")
            continue
    return None


# ----------------- Jalankan FastAPI di thread -----------------
def run_api_server(host: str, port: int):
    import uvicorn
    uvicorn.run(
        FASTAPI_MODULE,
        host=host,
        port=port,
        log_level="info",
        reload=False,
    )


# ----------------- Qt GUI + Tray -----------------
def start_qt_ui(api_port: int):
    from PySide6 import QtCore, QtGui, QtWidgets
    from .bridge import AgentBridge

    # ----------------- THEME -----------------
    class ThemeManager:
        def __init__(self):
            self.dark_mode = True

        def apply_theme(self, app, dark: bool):
            self.dark_mode = dark
            if dark:
                palette = QtGui.QPalette()
                palette.setColor(QtGui.QPalette.Window, QtGui.QColor(30, 30, 30))
                palette.setColor(QtGui.QPalette.WindowText, QtCore.Qt.white)
                palette.setColor(QtGui.QPalette.Base, QtGui.QColor(20, 20, 20))
                palette.setColor(QtGui.QPalette.AlternateBase, QtGui.QColor(45, 45, 45))
                palette.setColor(QtGui.QPalette.Text, QtCore.Qt.white)
                palette.setColor(QtGui.QPalette.Button, QtGui.QColor(60, 60, 60))
                palette.setColor(QtGui.QPalette.ButtonText, QtCore.Qt.white)
                app.setPalette(palette)
            else:
                app.setPalette(app.style().standardPalette())

    # ----------------- TOAST -----------------
    class Toast(QtWidgets.QLabel):
        def __init__(self, parent=None):
            super().__init__(parent)
            self.setStyleSheet("""
                QLabel {
                    background-color: rgba(0,0,0,180);
                    color: white;
                    padding: 8px 14px;
                    border-radius: 8px;
                    font-size: 13px;
                }
            """)
            self.setAlignment(QtCore.Qt.AlignCenter)
            self.setWindowFlags(
                QtCore.Qt.FramelessWindowHint
                | QtCore.Qt.Tool
                | QtCore.Qt.WindowStaysOnTopHint
            )
            self.setAttribute(QtCore.Qt.WA_TranslucentBackground)

            self.effect = QtWidgets.QGraphicsOpacityEffect(self)
            self.setGraphicsEffect(self.effect)
            self.animation = QtCore.QPropertyAnimation(self.effect, b"opacity")

            self.hide()

        def show_toast(self, message: str, duration: int = 2000):
            self.setText(message)
            self.adjustSize()
            if self.parent():
                geo = self.parent().geometry()
                self.move(
                    geo.x() + geo.width() - self.width() - 20,
                    geo.y() + geo.height() - self.height() - 20,
                )
            self.show()
            self.animation.stop()
            self.animation.setDuration(300)
            self.animation.setStartValue(0.0)
            self.animation.setEndValue(1.0)
            self.animation.start()
            QtCore.QTimer.singleShot(duration, self.fade_out)

        def fade_out(self):
            self.animation.stop()
            self.animation.setDuration(500)
            self.animation.setStartValue(1.0)
            self.animation.setEndValue(0.0)
            self.animation.start()
            self.animation.finished.connect(self.hide)

    # ----------------- MINI STATUS WINDOW -----------------
    class MiniStatusWindow(QtWidgets.QWidget):
        def __init__(self):
            super().__init__()
            self.setWindowFlags(
                QtCore.Qt.FramelessWindowHint
                | QtCore.Qt.Tool
                | QtCore.Qt.WindowStaysOnTopHint
            )
            self.setAttribute(QtCore.Qt.WA_TranslucentBackground, True)
            self.resize(220, 34)

            layout = QtWidgets.QHBoxLayout(self)
            layout.setContentsMargins(0, 0, 0, 0)

            self.label = QtWidgets.QLabel("🤖 Agent Router [Idle]")
            self.label.setAlignment(QtCore.Qt.AlignCenter)
            self.label.setStyleSheet("""
                QLabel {
                    background-color: rgba(50, 50, 50, 220);
                    color: white;
                    padding: 6px 12px;
                    border-radius: 12px;
                    font-size: 13px;
                }
            """)
            layout.addWidget(self.label)

            # posisi default: pojok kanan atas layar
            screen_geo = QtWidgets.QApplication.primaryScreen().geometry()
            self.move(screen_geo.width() - self.width() - 20, 40)

        def update_status(self, text: str):
            self.label.setText(f"🤖 Agent Router [{text}]")

    # ----------------- TITLE BAR -----------------
    class TitleBar(QtWidgets.QWidget):
        def __init__(self, parent=None, title_text="🤖 Agent Router"):
            super().__init__(parent)
            self.setFixedHeight(36)
            self.offset = None

            layout = QtWidgets.QHBoxLayout(self)
            layout.setContentsMargins(10, 0, 6, 0)
            layout.setSpacing(6)

            self.label = QtWidgets.QLabel(title_text)
            self.label.setStyleSheet("font-size: 16px; font-weight: 600;")
            layout.addWidget(self.label)

            layout.addStretch()

            # Theme toggle
            self.btn_theme = QtWidgets.QPushButton("🌙")
            self.btn_theme.setObjectName("titleBtn")
            self.btn_theme.setFixedSize(28, 24)
            layout.addWidget(self.btn_theme)

            self.btn_min = QtWidgets.QPushButton("—")
            self.btn_min.setObjectName("titleBtn")
            self.btn_min.setFixedSize(28, 24)
            self.btn_min.clicked.connect(lambda: parent.showMinimized() if parent else None)

            self.btn_close = QtWidgets.QPushButton("✕")
            self.btn_close.setObjectName("titleBtn")
            self.btn_close.setFixedSize(28, 24)
            self.btn_close.clicked.connect(lambda: parent.close() if parent else None)

            layout.addWidget(self.btn_min)
            layout.addWidget(self.btn_close)

            self.setCursor(QtCore.Qt.SizeAllCursor)

        def mousePressEvent(self, event):
            if event.button() == QtCore.Qt.LeftButton:
                try:
                    wh = self.window().windowHandle()
                    if wh and hasattr(wh, "startSystemMove"):
                        wh.startSystemMove()
                        event.accept()
                        return
                except Exception:
                    pass
                self.offset = event.globalPosition().toPoint() - self.window().frameGeometry().topLeft()
                event.accept()
            else:
                super().mousePressEvent(event)

        def mouseMoveEvent(self, event):
            if self.offset is not None and (event.buttons() & QtCore.Qt.LeftButton):
                self.window().move(event.globalPosition().toPoint() - self.offset)
                event.accept()
            else:
                super().mouseMoveEvent(event)

        def mouseReleaseEvent(self, event):
            self.offset = None
            super().mouseReleaseEvent(event)

    # ----------------- FLOATING MAIN WINDOW -----------------
    class FloatingWidget(QtWidgets.QWidget):
        def __init__(self, tray_icon=None, api_port=8001):
            super().__init__()
            api_url = f"http://{FASTAPI_HOST}:{api_port}"
            self.bridge = AgentBridge(api_url=api_url)
            self.tray_icon = tray_icon

            self.setWindowFlags(
                QtCore.Qt.FramelessWindowHint
                | QtCore.Qt.WindowStaysOnTopHint
                | QtCore.Qt.Tool
            )
            self.setAttribute(QtCore.Qt.WA_TranslucentBackground, True)
            self.setAcceptDrops(True)
            self.resize(420, 500)

            self.mini_status = MiniStatusWindow()

            # Frame utama
            self.card = QtWidgets.QFrame()
            self.card.setStyleSheet("""
                QFrame {
                    background: rgba(30, 30, 30, 220);
                    border-radius: 12px;
                    color: white;
                    font-size: 14px;
                }
                QPushButton {
                    background-color: #3a7bd5;
                    color: white;
                    border-radius: 6px;
                    padding: 6px 12px;
                }
                QPushButton:hover {
                    background-color: #285a9e;
                }
                QPushButton#titleBtn {
                    background: transparent;
                    border: none;
                    font-size: 14px;
                    padding: 4px 8px;
                    color: white;
                }
                QPushButton#titleBtn:hover {
                    background: rgba(255,255,255,0.2);
                    border-radius: 4px;
                }
            """)

            card_layout = QtWidgets.QVBoxLayout(self.card)
            main_layout = QtWidgets.QVBoxLayout(self)
            main_layout.setContentsMargins(0, 0, 0, 0)
            main_layout.addWidget(self.card)

            # Title bar
            self.title_widget = TitleBar(self, title_text="🤖 Agent Router")
            card_layout.addWidget(self.title_widget)

            # Refresh
            btn_refresh = QtWidgets.QPushButton(" Refresh Agents")
            btn_refresh.setIcon(QtGui.QIcon.fromTheme("view-refresh"))
            btn_refresh.clicked.connect(self.load_agents)
            card_layout.addWidget(btn_refresh)

            # Spinner
            self.spinner = QtWidgets.QLabel("Loading...")
            self.spinner.setAlignment(QtCore.Qt.AlignCenter)
            card_layout.addWidget(self.spinner)

            # Agent list
            self.agent_list = QtWidgets.QListWidget()
            card_layout.addWidget(self.agent_list)

            # Status bar
            self.status_bar = QtWidgets.QLabel("🔌 Connecting...")
            self.status_bar.setStyleSheet("font-size: 12px; color: lightgray;")
            card_layout.addWidget(self.status_bar)

            card_layout.addStretch()

            self.theme_manager = ThemeManager()
            self.theme_manager.apply_theme(QtWidgets.QApplication.instance(), True)
            self.title_widget.btn_theme.clicked.connect(self.toggle_theme)

            self.toast = Toast(self)
            self.load_agents()

        def toggle_theme(self):
            self.theme_manager.apply_theme(QtWidgets.QApplication.instance(), not self.theme_manager.dark_mode)
            self.title_widget.btn_theme.setText("☀️" if self.theme_manager.dark_mode else "🌙")
            self.toast.show_toast("Theme switched 🌗")

        def load_agents(self):
            self.spinner.show()
            self.agent_list.hide()
            self.status_bar.setText("🔄 Fetching agents...")
            self.mini_status.update_status("Fetching...")
            QtCore.QTimer.singleShot(100, self._fetch_agents)

        def _fetch_agents(self):
            agents = self.bridge.get_agents()
            self.spinner.hide()
            self.agent_list.show()
            self.agent_list.clear()

            if not agents:
                self.agent_list.addItem("❌ Tidak ada agent / API error")
                self.status_bar.setText("❌ API error")
                self.mini_status.update_status("Error")
                self.toast.show_toast("Gagal fetch agents ❌")
                return

            for agent in agents:
                item = QtWidgets.QListWidgetItem()
                btn = QtWidgets.QPushButton(" Run Demo")
                btn.setIcon(QtGui.QIcon.fromTheme("media-playback-start"))
                btn.clicked.connect(lambda _, a=agent: self.run_demo(a["id"]))

                widget = QtWidgets.QWidget()
                hbox = QtWidgets.QHBoxLayout(widget)
                hbox.addWidget(QtWidgets.QLabel(f"{agent['name']} ({agent['status']})"))
                hbox.addStretch()
                hbox.addWidget(btn)
                hbox.setContentsMargins(5, 2, 5, 2)

                item.setSizeHint(widget.sizeHint())
                self.agent_list.addItem(item)
                self.agent_list.setItemWidget(item, widget)

            self.status_bar.setText(f"✅ {len(agents)} agents loaded")
            self.mini_status.update_status(f"{len(agents)} ready")
            self.toast.show_toast("Agents updated ✅")

        def run_demo(self, agent_id: str):
            result = self.bridge.exec_request(agent_id, "echo hello from agent")
            status = result.get("status", "ok")
            self.toast.show_toast(f"Run {agent_id}: {status}")
            self.mini_status.update_status(f"Running {agent_id}")

        def closeEvent(self, event):
            if self.tray_icon and self.tray_icon.isVisible():
                event.ignore()
                self.hide()
                self.mini_status.show()
                self.tray_icon.showMessage(
                    "Agent Router", "Minimized to status widget", QtGui.QIcon(), 2000
                )
            else:
                self.mini_status.close()
                QtWidgets.QApplication.instance().quit()
                event.accept()

        # Drag & Drop File
        def dragEnterEvent(self, event):
            if event.mimeData().hasUrls():
                event.acceptProposedAction()
            else:
                super().dragEnterEvent(event)

        def dropEvent(self, event):
            if event.mimeData().hasUrls():
                urls = event.mimeData().urls()
                if urls:
                    filepath = urls[0].toLocalFile()
                    print(f"File dropped: {filepath}")
                    self.toast.show_toast(f"Dropped: {filepath.split('/')[-1]}")
            else:
                super().dropEvent(event)

    # init Qt
    # app = QtWidgets.QApplication(sys.argv)
    # app.setApplicationName("Agent Router")
    # app.setQuitOnLastWindowClosed(True)

    # tray = None
    # if QtWidgets.QSystemTrayIcon.isSystemTrayAvailable():
    #     tray = QtWidgets.QSystemTrayIcon(QtGui.QIcon.fromTheme("applications-system"))
    #     tray.setToolTip("Agent Router")
    #     menu = QtWidgets.QMenu()
    #     show_action = menu.addAction("Show")
    #     hide_action = menu.addAction("Hide")
    #     quit_action = menu.addAction("Quit")
    #     tray.setContextMenu(menu)
    # else:
    #     print("⚠️ System tray not available.")

    # window = FloatingWidget(tray_icon=tray, api_port=api_port)
    window = FloatingWidget(api_port=api_port)
    tray_manager = TrayManager(app, window, api_port=api_port)    
    window.show()

    if tray:
        show_action.triggered.connect(lambda: (window.show(), window.raise_(), window.mini_status.hide()))
        hide_action.triggered.connect(lambda: (window.hide(), window.mini_status.show()))
        quit_action.triggered.connect(lambda: (tray.hide(), app.quit()))

        def on_activated(reason):
            if reason == QtWidgets.QSystemTrayIcon.DoubleClick:
                if window.isVisible():
                    window.hide()
                    window.mini_status.show()
                else:
                    window.show()
                    window.raise_()
                    window.mini_status.hide()
        tray.activated.connect(on_activated)
        tray.show()

    def sig_handler(*args):
        app.quit()

    signal.signal(signal.SIGINT, sig_handler)
    signal.signal(signal.SIGTERM, sig_handler)
    
    timer = QtCore.QTimer()
    timer.start(500)
    timer.timeout.connect(lambda: None)

    sys.exit(app.exec())


    class EventListener(QtCore.QObject):
        event_received = QtCore.Signal(dict)

        def __init__(self, api_port=8001):
            super().__init__()
            self.api_port = api_port
            self.running = True
            self.thread = threading.Thread(target=self.run_loop, daemon=True)
            self.thread.start()

        def run_loop(self):
            asyncio.run(self._run())

        async def _run(self):
            uri = f"ws://127.0.0.1:{self.api_port}/ws/events"
            while self.running:
                try:
                    async with websockets.connect(uri) as ws:
                        print("[EventListener] Connected to WS")
                        while True:
                            msg = await ws.recv()
                            data = json.loads(msg)
                            self.event_received.emit(data)
                except Exception as e:
                    print(f"[EventListener] reconnecting: {e}")
                    await asyncio.sleep(2)

# ----------------- Main -----------------
if __name__ == "__main__":
    fastapi_port = find_available_port(FASTAPI_HOST, 8001)
    if fastapi_port is None:
        print("❌ Could not find an available port for the API server.")
        sys.exit(1)
    
    print(f"✅ API server starting on port {fastapi_port}...")

    server_thread = threading.Thread(target=run_api_server, args=(FASTAPI_HOST, fastapi_port), daemon=True)
    server_thread.start()

    def wait_for_server(host, port, timeout=10.0):
        start = time.time()
        while True:
            try:
                with socket.create_connection((host, port), timeout=1):
                    return True
            except Exception:
                if time.time() - start > timeout:
                    return False
                time.sleep(0.2)

    if not wait_for_server(FASTAPI_HOST, fastapi_port, timeout=12.0):
        print(f"❌ Server tidak start di {FASTAPI_HOST}:{fastapi_port}")
        sys.exit(1)

    start_qt_ui(api_port=fastapi_port)
