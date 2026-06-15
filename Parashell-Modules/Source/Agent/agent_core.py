from __future__ import annotations

import argparse
import os
import sys
import threading

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import (
    QWebEnginePage,
    QWebEngineProfile,
    QWebEngineScript,
    QWebEngineSettings,
)
from PySide6.QtWebEngineWidgets import QWebEngineView

import mcp.types as mcp_types
from mcp.shared.message import SessionMessage

import agent_config

_stdout_lock = threading.Lock()


def _eprint(message: str) -> None:
    sys.stderr.write(message + "\n")
    sys.stderr.flush()


def _emit_protocol(line: str) -> None:
    with _stdout_lock:
        sys.stdout.write(line + "\n")
        sys.stdout.flush()


def _read_qwebchannel_js() -> str:
    resource = QtCore.QFile(":/qtwebchannel/qwebchannel.js")
    mode = QtCore.QIODevice.OpenModeFlag.ReadOnly | QtCore.QIODevice.OpenModeFlag.Text
    if not resource.open(mode):
        raise RuntimeError(
            "Unable to load qwebchannel.js from the Qt resource system. "
            "QtWebChannel is not available in this environment."
        )
    try:
        data = bytes(resource.readAll().data()).decode("utf-8")
    finally:
        resource.close()
    if not data.strip():
        raise RuntimeError("qwebchannel.js resource was empty.")
    return data


def _channel_bootstrap_js() -> str:
    return """
(function () {
  function install() {
    if (typeof QWebChannel === "undefined" || !window.qt || !qt.webChannelTransport) {
      window.setTimeout(install, 25);
      return;
    }
    new QWebChannel(qt.webChannelTransport, function (channel) {
      var native = channel.objects.mcp_native;
      window.mcp = {
        send: function (payload) {
          native.send(payload);
        },
        stop: function () {
          native.stop();
        },
        stdout: native.stdout,
        stderr: native.stderr,
        exited: native.exited,
        ready: native.ready,
      };
      window.dispatchEvent(new Event("mcp-ready"));
      try {
        native.notifyReady();
      } catch (err) {}
    });
  }
  install();
})();
"""


class McpInProcessBridge(QObject):
    stdout = Signal(str)
    stderr = Signal(str)
    exited = Signal(int)
    ready = Signal()

    _relay_stdout = Signal(str)
    _relay_stderr = Signal(str)
    _relay_exited = Signal(int)

    def __init__(self, bridge_dir: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._bridge_dir = bridge_dir
        self._relay_stdout.connect(self.stdout)
        self._relay_stderr.connect(self.stderr)
        self._relay_exited.connect(self.exited)
        self._portal = None
        self._read_writer = None
        self._cancel_scope = None
        self._ready_event = threading.Event()
        self._stopped = False
        self._thread = threading.Thread(
            target=self._thread_main, name="mcp-bridge", daemon=True
        )
        self._thread.start()

    def _import_bridge(self):
        if self._bridge_dir not in sys.path:
            sys.path.insert(0, self._bridge_dir)
        import bridge

        return bridge

    def _thread_main(self) -> None:
        try:
            from anyio.from_thread import start_blocking_portal
        except Exception as exc:
            self._relay_stderr.emit("Parashell Agent: anyio unavailable: " + str(exc))
            self._relay_exited.emit(1)
            return

        try:
            bridge = self._import_bridge()
        except Exception as exc:
            self._relay_stderr.emit(
                "Parashell Agent: failed to import MCP bridge: " + str(exc)
            )
            self._relay_exited.emit(1)
            return

        try:
            import bridge_prompts

            bridge_prompts.register()
        except Exception as exc:
            self._relay_stderr.emit(
                "Parashell Agent: bridge prompt registration failed: " + str(exc)
            )

        try:
            with start_blocking_portal() as portal:
                self._portal = portal
                future = portal.start_task_soon(self._serve, bridge)
                self._ready_event.set()
                future.result()
        except Exception as exc:
            self._relay_stderr.emit("Parashell Agent: MCP bridge stopped: " + str(exc))
        finally:
            self._ready_event.set()
            if not self._stopped:
                self._relay_exited.emit(0)

    async def _serve(self, bridge) -> None:
        import anyio

        read_writer, read_reader = anyio.create_memory_object_stream(100)
        write_sender, write_reader = anyio.create_memory_object_stream(100)
        self._read_writer = read_writer
        server = bridge.mcp._mcp_server
        init_options = server.create_initialization_options()

        async def pump_output() -> None:
            async with write_reader:
                async for session_message in write_reader:
                    line = session_message.message.model_dump_json(
                        by_alias=True, exclude_none=True
                    )
                    self._relay_stdout.emit(line + "\n")

        async with anyio.create_task_group() as task_group:
            self._cancel_scope = task_group.cancel_scope
            task_group.start_soon(pump_output)
            await server.run(read_reader, write_sender, init_options)
            task_group.cancel_scope.cancel()

    @Slot()
    def notifyReady(self) -> None:
        self.ready.emit()

    @Slot(str)
    def send(self, payload: str) -> None:
        if not self._ready_event.wait(timeout=15):
            return
        portal = self._portal
        writer = self._read_writer
        if portal is None or writer is None or self._stopped:
            return
        try:
            message = mcp_types.JSONRPCMessage.model_validate_json(payload)
        except Exception as exc:
            self._relay_stderr.emit(
                "Parashell Agent: discarding invalid MCP payload: " + str(exc)
            )
            return
        try:
            portal.start_task_soon(writer.send, SessionMessage(message))
        except Exception as exc:
            self._relay_stderr.emit("Parashell Agent: MCP send failed: " + str(exc))

    @Slot()
    def stop(self) -> None:
        self.shutdown()

    def shutdown(self) -> None:
        if self._stopped:
            return
        self._stopped = True
        portal = self._portal
        if portal is None:
            return

        async def _cancel() -> None:
            if self._cancel_scope is not None:
                self._cancel_scope.cancel()

        try:
            portal.start_task_soon(_cancel)
        except Exception:
            pass


class _EmbedWindow(QtWidgets.QWidget):
    def __init__(self, bridge: McpInProcessBridge) -> None:
        super().__init__(
            None,
            QtCore.Qt.WindowType.FramelessWindowHint
            | QtCore.Qt.WindowType.Tool
            | QtCore.Qt.WindowType.NoDropShadowWindowHint,
        )
        self._bridge = bridge
        self.setObjectName("ParashellAgentEmbedWindow")
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_NativeWindow, True)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_QuitOnClose, False)

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:
        self._bridge.shutdown()
        super().closeEvent(event)


class _OverlayWindow(QtWidgets.QWidget):
    def __init__(self, bridge: McpInProcessBridge) -> None:
        super().__init__(
            None,
            QtCore.Qt.WindowType.FramelessWindowHint
            | QtCore.Qt.WindowType.Window
            | QtCore.Qt.WindowType.WindowStaysOnTopHint
            | QtCore.Qt.WindowType.NoDropShadowWindowHint,
        )
        self._bridge = bridge
        self.setObjectName("ParashellAgentOverlayWindow")
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_QuitOnClose, False)

    def changeEvent(self, event: QtCore.QEvent) -> None:
        if event.type() == QtCore.QEvent.Type.ActivationChange:
            _emit_protocol(
                agent_config.FOCUS_MARKER + ("1" if self.isActiveWindow() else "0")
            )
        super().changeEvent(event)

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:
        self._bridge.shutdown()
        super().closeEvent(event)


class _WindowController(QObject):
    _apply_geometry = Signal(int, int, int, int)
    _apply_visible = Signal(bool)

    def __init__(
        self,
        mode: str,
        bridge: McpInProcessBridge,
        view: QWebEngineView,
        width: int,
        height: int,
    ) -> None:
        super().__init__()
        self._mode = mode
        self._bridge = bridge
        self._view = view
        self._width = max(width, agent_config.MIN_SIDEBAR_WIDTH)
        self._height = max(height, 200)
        self._window: QtWidgets.QWidget | None = None
        self._apply_geometry.connect(self._on_geometry)
        self._apply_visible.connect(self._on_visible)

    def start(self) -> None:
        if self._mode == agent_config.MODE_OVERLAY:
            window: QtWidgets.QWidget = _OverlayWindow(self._bridge)
        else:
            window = _EmbedWindow(self._bridge)
        layout = QtWidgets.QVBoxLayout(window)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._view)
        window.resize(self._width, self._height)
        if self._mode == agent_config.MODE_OVERLAY:
            window.setVisible(False)
        else:
            window.move(-32000, -32000)
            window.show()
            self._view.setFocus(QtCore.Qt.FocusReason.OtherFocusReason)
        self._window = window

    def win_id(self) -> int:
        if self._window is None:
            return 0
        return int(self._window.winId())

    @Slot(int, int, int, int)
    def _on_geometry(self, x: int, y: int, w: int, h: int) -> None:
        if self._window is not None:
            self._window.setGeometry(x, y, max(w, 1), max(h, 1))

    @Slot(bool)
    def _on_visible(self, visible: bool) -> None:
        window = self._window
        if window is None:
            return
        if visible:
            window.show()
            window.raise_()
        else:
            window.hide()

    def handle_line(self, line: str) -> None:
        if line.startswith(agent_config.GEOM_MARKER):
            payload = line[len(agent_config.GEOM_MARKER) :]
            parts = payload.split(",")
            if len(parts) == 4:
                try:
                    x, y, w, h = (int(float(part)) for part in parts)
                except ValueError:
                    return
                self._apply_geometry.emit(x, y, w, h)
        elif line.startswith(agent_config.SHOW_MARKER):
            value = line[len(agent_config.SHOW_MARKER) :].strip()
            self._apply_visible.emit(value not in ("0", "false", "False", ""))


def _watch_stdin(app: QtWidgets.QApplication, controller: _WindowController) -> None:
    stream = sys.stdin
    if stream is None:
        return
    try:
        while True:
            chunk = stream.readline()
            if chunk == "":
                break
            line = chunk.strip()
            if line:
                controller.handle_line(line)
    except Exception:
        pass
    QtCore.QMetaObject.invokeMethod(
        app, "quit", QtCore.Qt.ConnectionType.QueuedConnection
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--agent-url", default=agent_config.agent_url())
    parser.add_argument("--ua-version", default=agent_config.VERSION)
    parser.add_argument("--bridge-dir", required=True)
    parser.add_argument("--width", type=int, default=agent_config.DEFAULT_SIDEBAR_WIDTH)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument(
        "--mode",
        choices=[agent_config.MODE_EMBED, agent_config.MODE_OVERLAY],
        default=agent_config.MODE_EMBED,
    )
    args = parser.parse_args()

    QtCore.QCoreApplication.setAttribute(
        QtCore.Qt.ApplicationAttribute.AA_ShareOpenGLContexts
    )

    app = QtWidgets.QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    user_agent = agent_config.USER_AGENT_PREFIX + args.ua_version
    profile = QWebEngineProfile("parashell-agent", app)
    profile.setHttpUserAgent(user_agent)

    bridge = McpInProcessBridge(os.path.abspath(args.bridge_dir))

    channel = QWebChannel(app)
    channel.registerObject("mcp_native", bridge)

    page = QWebEnginePage(profile, app)
    page.setWebChannel(channel)

    settings = page.settings()
    settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
    settings.setAttribute(QWebEngineSettings.WebAttribute.LocalStorageEnabled, True)
    settings.setAttribute(QWebEngineSettings.WebAttribute.ScrollAnimatorEnabled, True)

    bootstrap = QWebEngineScript()
    bootstrap.setName("parashell-mcp-bridge")
    bootstrap.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
    bootstrap.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
    bootstrap.setRunsOnSubFrames(False)
    bootstrap.setSourceCode(_read_qwebchannel_js() + "\n" + _channel_bootstrap_js())
    page.scripts().insert(bootstrap)

    view = QWebEngineView()
    view.setPage(page)

    controller = _WindowController(args.mode, bridge, view, args.width, args.height)
    controller.start()

    page.load(QtCore.QUrl(args.agent_url))

    if args.mode == agent_config.MODE_EMBED:
        _emit_protocol(agent_config.WINID_MARKER + str(controller.win_id()))
    _emit_protocol(agent_config.EMBED_READY_MARKER)

    stdin_thread = threading.Thread(
        target=_watch_stdin, args=(app, controller), name="stdin-watch", daemon=True
    )
    stdin_thread.start()

    app.aboutToQuit.connect(bridge.shutdown)

    exit_code = app.exec()
    bridge.shutdown()
    try:
        sys.stdout.flush()
        sys.stderr.flush()
    except Exception:
        pass
    os._exit(exit_code if isinstance(exit_code, int) else 0)
