import json
import subprocess
import sys
import threading
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, QUrl, Qt, Signal, Slot
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWidgets import QMainWindow, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget
from PySide6.QtWebEngineCore import QWebEngineScript, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView

from PySide6.QtGui import QIcon

from loader import SpinnerWidget


HOLD_AFTER_READY_MS = 3000


class McpWebChannel(QObject):
    stdout = Signal(str)
    stderr = Signal(str)
    exited = Signal(int)
    ready = Signal()

    def __init__(self, command, args=None, cwd=None, env=None, parent=None):
        super().__init__(parent)

        self.command = command
        self.args = list(args or [])
        self.cwd = cwd
        self.env = env
        self.process = None

    def start(self):
        if self.process is not None:
            return

        try:
            self.process = subprocess.Popen(
                [self.command, *self.args],
                cwd=self.cwd,
                env=self.env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )
        except Exception as exc:
            self.process = None
            self.stderr.emit(str(exc))
            self.exited.emit(-1)
            return

        threading.Thread(target=self._read_stdout, daemon=True).start()
        threading.Thread(target=self._read_stderr, daemon=True).start()
        threading.Thread(target=self._wait, daemon=True).start()

        self.ready.emit()

    @Slot(str)
    def send(self, payload):
        if self.process is None or self.process.poll() is not None:
            self.stderr.emit("MCP process is not running")
            return

        try:
            parsed = json.loads(payload)
            line = json.dumps(parsed, separators=(",", ":"))
            self.process.stdin.write(line + "\n")
            self.process.stdin.flush()
        except Exception as exc:
            self.stderr.emit(str(exc))

    @Slot()
    def stop(self):
        if self.process is None or self.process.poll() is not None:
            return

        try:
            self.process.terminate()
            self.process.wait(timeout=5)
        except Exception:
            try:
                self.process.kill()
            except Exception:
                pass

    def _read_stdout(self):
        try:
            for line in self.process.stdout:
                line = line.strip()
                if line:
                    self.stdout.emit(line)
        except Exception as exc:
            self.stderr.emit(str(exc))

    def _read_stderr(self):
        try:
            for line in self.process.stderr:
                line = line.strip()
                if line:
                    self.stderr.emit(line)
        except Exception as exc:
            self.stderr.emit(str(exc))

    def _wait(self):
        code = self.process.wait()
        self.exited.emit(code)


class QtWebEngineWidget(QWidget):
    def __init__(self, url="http://localhost:3000", mcp_command=None, mcp_args=None, user_agent=None, parent=None):
        super().__init__(parent)

        self._initial_url = url

        self.view = QWebEngineView(self)
        self.view.page().profile().setHttpUserAgent(
            user_agent or "PS-ELoader/1.2"
        )
        self.view.page().settings().setAttribute(
            QWebEngineSettings.WebAttribute.ShowScrollBars, False
        )
        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.view.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.channel = QWebChannel(self.view.page())
        self.mcp = McpWebChannel(mcp_command, mcp_args or [], parent=self) if mcp_command else None

        if self.mcp:
            self.channel.registerObject("mcp", self.mcp)
            self.view.page().setWebChannel(self.channel)

        self._install_scroll_suppression_script()
        self._install_webchannel_script()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.view)

        self.setLayout(layout)
        self.setContentsMargins(0, 0, 0, 0)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def start(self):
        if self.mcp:
            self.mcp.start()
        self.view.setUrl(QUrl(self._initial_url))

    def _install_scroll_suppression_script(self):
        script = QWebEngineScript()
        script.setName("suppress-root-scroll")
        script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
        script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        script.setRunsOnSubFrames(False)
        script.setSourceCode("""
            (() => {
                const style = document.createElement("style");
                style.textContent = "html,body{overflow:hidden!important;scrollbar-width:none!important;}html::-webkit-scrollbar,body::-webkit-scrollbar{display:none!important;}";
                (document.head || document.documentElement).appendChild(style);
            })();
        """)
        self.view.page().scripts().insert(script)

    def _install_webchannel_script(self):
        script = QWebEngineScript()
        script.setName("mcp-webchannel")
        script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentReady)
        script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        script.setRunsOnSubFrames(False)
        script.setSourceCode("""
            (() => {
                if (window.__mcpWebChannelInstalled) return;
                window.__mcpWebChannelInstalled = true;

                const bind = () => {
                    new QWebChannel(qt.webChannelTransport, channel => {
                        window.mcp = channel.objects.mcp;
                        window.dispatchEvent(new Event("mcp-ready"));
                    });
                };

                if (window.QWebChannel) {
                    bind();
                    return;
                }

                const s = document.createElement("script");
                s.src = "qrc:///qtwebchannel/qwebchannel.js";
                s.onload = bind;
                (document.head || document.body || document.documentElement).appendChild(s);
            })();
        """)
        self.view.page().scripts().insert(script)

    def load(self, url):
        self.view.setUrl(QUrl(url))

    def reload(self):
        self.view.reload()

    def back(self):
        self.view.back()

    def forward(self):
        self.view.forward()

    def closeEvent(self, event):
        if self.mcp:
            self.mcp.stop()
        super().closeEvent(event)


class WebEngineWindow(QMainWindow):
    def __init__(self, url="http://localhost:3000", mcp_command=None, mcp_args=None, user_agent=None):
        super().__init__()

        self.setWindowTitle("psembed DEVKIT")
        self.setWindowIcon(QIcon(str(Path(__file__).parent / "icon.ico")))
        self.setMinimumSize(400, 800)

        self.page_loaded = False
        self.mcp_ready = False
        self.revealed = False

        self.stack = QStackedWidget(self)

        self.loader = SpinnerWidget(self.stack)

        self.web = QtWebEngineWidget(url, mcp_command, mcp_args, user_agent, self.stack)

        self.stack.addWidget(self.loader)
        self.stack.addWidget(self.web)
        self.stack.setCurrentWidget(self.loader)

        self.setCentralWidget(self.stack)

        self.web.view.loadFinished.connect(self._on_page_loaded)

        if self.web.mcp:
            self.web.mcp.ready.connect(self._on_mcp_ready)
        else:
            self.mcp_ready = True

        self.setContentsMargins(0, 0, 0, 0)
        self.setStyleSheet("""
            QMainWindow {
                border: none;
                margin: 0;
                padding: 0;
            }

            QWidget {
                border: none;
                margin: 0;
                padding: 0;
            }

            QWebEngineView {
                border: none;
                margin: 0;
                padding: 0;
            }
        """)

    def start(self):
        self.web.start()

    def _on_page_loaded(self, ok):
        self.page_loaded = True
        self._maybe_begin_hold()

    def _on_mcp_ready(self):
        self.mcp_ready = True
        self._maybe_begin_hold()

    def _maybe_begin_hold(self):
        if self.revealed:
            return
        if self.page_loaded and self.mcp_ready:
            self.revealed = True
            QTimer.singleShot(HOLD_AFTER_READY_MS, self._reveal)

    def _reveal(self):
        self.stack.setCurrentWidget(self.web)
        self.loader.timer.stop()

    def closeEvent(self, event):
        if self.web.mcp:
            self.web.mcp.stop()
        super().closeEvent(event)
