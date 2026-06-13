from __future__ import annotations

import argparse
import os
import signal
import subprocess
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

import agent_config


def _eprint(message: str) -> None:
    sys.stderr.write(message + "\n")
    sys.stderr.flush()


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


class McpProcessBridge(QObject):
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
        self._proc: subprocess.Popen | None = None
        self._stdin_lock = threading.Lock()
        self._stopped = False
        self._readers: list[threading.Thread] = []
        self._relay_stdout.connect(self.stdout)
        self._relay_stderr.connect(self.stderr)
        self._relay_exited.connect(self.exited)
        self._start_process()

    def _build_env(self) -> dict[str, str]:
        env = os.environ.copy()
        existing = env.get("PYTHONPATH", "")
        if existing:
            env["PYTHONPATH"] = self._bridge_dir + os.pathsep + existing
        else:
            env["PYTHONPATH"] = self._bridge_dir
        env["PYTHONUNBUFFERED"] = "1"
        return env

    def _start_process(self) -> None:
        bridge_file = os.path.join(self._bridge_dir, "bridge.py")
        if not os.path.isfile(bridge_file):
            _eprint(
                "Parashell Agent embed: bridge.py not found in "
                + self._bridge_dir
                + "; MCP tools will be unavailable."
            )
            return

        popen_kwargs: dict = {
            "cwd": self._bridge_dir,
            "env": self._build_env(),
            "stdin": subprocess.PIPE,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
        }
        if sys.platform == "win32":
            popen_kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW

        try:
            self._proc = subprocess.Popen(
                [sys.executable, "-c", "import bridge; bridge.main()"],
                **popen_kwargs,
            )
        except Exception as exc:
            _eprint("Parashell Agent embed: failed to launch MCP bridge: " + str(exc))
            self._proc = None
            return

        out_thread = threading.Thread(
            target=self._pump_stdout, name="mcp-stdout", daemon=True
        )
        err_thread = threading.Thread(
            target=self._pump_stderr, name="mcp-stderr", daemon=True
        )
        wait_thread = threading.Thread(
            target=self._await_exit, name="mcp-wait", daemon=True
        )
        self._readers = [out_thread, err_thread, wait_thread]
        out_thread.start()
        err_thread.start()
        wait_thread.start()

    def _pump_stdout(self) -> None:
        proc = self._proc
        if proc is None or proc.stdout is None:
            return
        for raw in iter(proc.stdout.readline, b""):
            text = raw.decode("utf-8", errors="replace")
            self._relay_stdout.emit(text)
        try:
            proc.stdout.close()
        except Exception:
            pass

    def _pump_stderr(self) -> None:
        proc = self._proc
        if proc is None or proc.stderr is None:
            return
        for raw in iter(proc.stderr.readline, b""):
            text = raw.decode("utf-8", errors="replace")
            self._relay_stderr.emit(text)
            _eprint("Parashell Agent MCP: " + text.rstrip())
        try:
            proc.stderr.close()
        except Exception:
            pass

    def _await_exit(self) -> None:
        proc = self._proc
        if proc is None:
            return
        code = proc.wait()
        if not self._stopped:
            self._relay_exited.emit(int(code))

    @Slot()
    def notifyReady(self) -> None:
        self.ready.emit()

    @Slot(str)
    def send(self, payload: str) -> None:
        proc = self._proc
        if proc is None or proc.stdin is None:
            return
        line = payload if payload.endswith("\n") else payload + "\n"
        with self._stdin_lock:
            try:
                proc.stdin.write(line.encode("utf-8"))
                proc.stdin.flush()
            except (BrokenPipeError, ValueError, OSError) as exc:
                _eprint("Parashell Agent embed: send failed: " + str(exc))

    @Slot()
    def stop(self) -> None:
        self.shutdown()

    def shutdown(self) -> None:
        if self._stopped:
            return
        self._stopped = True
        proc = self._proc
        if proc is None:
            return
        try:
            if proc.poll() is None:
                if sys.platform == "win32":
                    proc.terminate()
                else:
                    proc.send_signal(signal.SIGTERM)
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=3)
        except Exception:
            pass


class _EmbedWindow(QtWidgets.QWidget):
    def __init__(self, bridge: McpProcessBridge) -> None:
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


def _watch_stdin(app: QtWidgets.QApplication) -> None:
    stream = sys.stdin
    if stream is None:
        return
    try:
        while True:
            chunk = stream.readline()
            if chunk == "":
                break
    except Exception:
        pass
    QtCore.QMetaObject.invokeMethod(
        app, "quit", QtCore.Qt.ConnectionType.QueuedConnection
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--agent-url", default=agent_config.agent_url())
    parser.add_argument("--ua-version", default=agent_config.VERSION)
    parser.add_argument("--bridge-dir", required=True)
    parser.add_argument("--width", type=int, default=agent_config.DEFAULT_SIDEBAR_WIDTH)
    parser.add_argument("--height", type=int, default=720)
    args = parser.parse_args()

    QtCore.QCoreApplication.setAttribute(
        QtCore.Qt.ApplicationAttribute.AA_ShareOpenGLContexts
    )

    app = QtWidgets.QApplication(sys.argv)

    user_agent = agent_config.USER_AGENT_PREFIX + args.ua_version
    profile = QWebEngineProfile("parashell-agent", app)
    profile.setHttpUserAgent(user_agent)

    bridge = McpProcessBridge(os.path.abspath(args.bridge_dir))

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

    window = _EmbedWindow(bridge)
    layout = QtWidgets.QVBoxLayout(window)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(0)
    layout.addWidget(view)
    window.resize(
        max(args.width, agent_config.MIN_SIDEBAR_WIDTH), max(args.height, 200)
    )
    window.move(-32000, -32000)
    window.show()

    page.load(QtCore.QUrl(args.agent_url))

    win_id = int(window.winId())
    sys.stdout.write(agent_config.WINID_MARKER + str(win_id) + "\n")
    sys.stdout.flush()
    sys.stdout.write(agent_config.EMBED_READY_MARKER + "\n")
    sys.stdout.flush()

    stdin_thread = threading.Thread(
        target=_watch_stdin, args=(app,), name="stdin-watch", daemon=True
    )
    stdin_thread.start()

    app.aboutToQuit.connect(bridge.shutdown)

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
