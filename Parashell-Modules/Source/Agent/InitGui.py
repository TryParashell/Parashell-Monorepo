import atexit
import ctypes
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import FreeCAD
import FreeCADGui

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import QObject, Signal

import agent_config

_singleton = None
_win_job_handle = None


def _module_dir():
    return os.path.dirname(os.path.abspath(__file__))


def _env_python(env_root: Path):
    if sys.platform == "win32":
        for name in ("python.exe", os.path.join("Scripts", "python.exe")):
            candidate = env_root / name
            if candidate.is_file():
                return str(candidate)
        return None
    candidate = env_root / "bin" / "python"
    if candidate.is_file():
        return str(candidate)
    return None


def _candidate_start_dirs():
    starts = [_module_dir(), os.path.dirname(os.path.abspath(sys.executable))]
    try:
        starts.append(FreeCAD.getHomePath())
    except Exception:
        pass
    starts.append(os.getcwd())
    seen = set()
    unique = []
    for start in starts:
        if start and start not in seen:
            seen.add(start)
            unique.append(start)
    return unique


_PS_ENV_NAMES = ("default", "ps-plugins")


def _iter_pixi_env_roots(ancestor: Path):
    bases = [ancestor / ".pixi" / "envs"]
    if ancestor.name == "envs":
        bases.append(ancestor)
    try:
        children = [child for child in ancestor.iterdir() if child.is_dir()]
    except OSError:
        children = []
    for child in children:
        bases.append(child / ".pixi" / "envs")
    for base in bases:
        try:
            if not base.is_dir():
                continue
            envs = sorted(env for env in base.iterdir() if env.is_dir())
        except OSError:
            continue
        for env in envs:
            yield env


def _python_has_webengine(python_path: str) -> bool:
    interpreter = Path(python_path)
    for root in (interpreter.parent, interpreter.parent.parent):
        candidates = [root / "Lib" / "site-packages" / "PySide6"]
        lib = root / "lib"
        try:
            if lib.is_dir():
                for child in lib.iterdir():
                    if child.name.startswith("python"):
                        candidates.append(child / "site-packages" / "PySide6")
        except OSError:
            pass
        for pyside_dir in candidates:
            try:
                if pyside_dir.is_dir():
                    for entry in pyside_dir.iterdir():
                        if entry.name.startswith("QtWebEngine"):
                            return True
            except OSError:
                continue
    return False


def _candidate_python_interpreters():
    seen = set()
    ordered = []

    def add(python):
        if not python:
            return
        try:
            key = str(Path(python).resolve())
        except Exception:
            key = python
        if key not in seen:
            seen.add(key)
            ordered.append(python)

    named = []
    other = []
    for start in _candidate_start_dirs():
        try:
            base = Path(start).resolve()
        except Exception:
            continue
        for ancestor in [base, *base.parents]:
            for env_root in _iter_pixi_env_roots(ancestor):
                python = _env_python(env_root)
                if not python:
                    continue
                if env_root.name in _PS_ENV_NAMES:
                    named.append((_PS_ENV_NAMES.index(env_root.name), python))
                else:
                    other.append(python)

    named.sort(key=lambda item: item[0])
    for _, python in named:
        add(python)
    for python in other:
        add(python)

    bundled = _find_freecad_python()
    if bundled:
        add(bundled[0])

    return ordered


def _find_pixi_env_python():
    candidates = _candidate_python_interpreters()
    if not candidates:
        return None
    for python in candidates:
        if _python_has_webengine(python):
            return [python]
    return [candidates[0]]


def _bundled_python_in(base: Path):
    if sys.platform == "win32":
        names = ("python.exe", os.path.join("bin", "python.exe"))
    else:
        names = (os.path.join("bin", "python"), "python")
    for name in names:
        candidate = base / name
        if candidate.is_file():
            return str(candidate)
    return None


def _find_freecad_python():
    bases = []
    try:
        bases.append(Path(os.path.abspath(sys.executable)))
    except Exception:
        pass
    try:
        bases.append(Path(FreeCAD.getHomePath()))
    except Exception:
        pass
    seen = set()
    for raw in bases:
        try:
            resolved = raw.resolve()
        except Exception:
            continue
        start = resolved if resolved.is_dir() else resolved.parent
        for ancestor in [start, *list(start.parents)[:3]]:
            if ancestor in seen:
                continue
            seen.add(ancestor)
            python = _bundled_python_in(ancestor)
            if python:
                return [python]
    return None


def _find_pixi_manifest():
    override = os.environ.get(agent_config.ENV_PIXI_MANIFEST, "").strip()
    if override and os.path.isfile(override):
        return override
    for start in _candidate_start_dirs():
        try:
            base = Path(start).resolve()
        except Exception:
            continue
        for ancestor in [base, *base.parents]:
            manifest = ancestor / "pixi.toml"
            if manifest.is_file():
                return str(manifest)
            try:
                children = [child for child in ancestor.iterdir() if child.is_dir()]
            except OSError:
                children = []
            for child in children:
                child_manifest = child / "pixi.toml"
                if child_manifest.is_file():
                    for env_name in _PS_ENV_NAMES:
                        if (child / ".pixi" / "envs" / env_name).is_dir():
                            return str(child_manifest)
    return None


def _resolve_ps_python():
    override = os.environ.get(agent_config.ENV_PS_PLUGINS_PYTHON, "").strip()
    if override:
        return [override]

    env_python = _find_pixi_env_python()
    if env_python:
        return env_python

    pixi = shutil.which("pixi")
    manifest = _find_pixi_manifest()
    if pixi and manifest:
        return [pixi, "run", "--manifest-path", manifest, "python"]

    return None


def _resolve_bridge_dir():
    override = os.environ.get(agent_config.ENV_BRIDGE_DIR, "").strip()
    if override and os.path.isfile(os.path.join(override, "bridge.py")):
        return override

    sibling = os.path.join(os.path.dirname(_module_dir()), "Bridge")
    if os.path.isfile(os.path.join(sibling, "bridge.py")):
        return sibling

    for start in _candidate_start_dirs():
        try:
            base = Path(start).resolve()
        except Exception:
            continue
        for ancestor in [base, *base.parents]:
            for name in ("Mod", "Ext"):
                candidate = ancestor / name / "Bridge"
                if (candidate / "bridge.py").is_file():
                    return str(candidate)
    return None


def _create_win_job():
    global _win_job_handle
    if sys.platform != "win32" or _win_job_handle is not None:
        return

    kernel32 = ctypes.windll.kernel32
    job = kernel32.CreateJobObjectW(None, None)
    if not job:
        return

    class _BASIC(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", ctypes.c_uint32),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", ctypes.c_uint32),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", ctypes.c_uint32),
            ("SchedulingClass", ctypes.c_uint32),
        ]

    class _IO(ctypes.Structure):
        _fields_ = [
            ("ReadOperationCount", ctypes.c_uint64),
            ("WriteOperationCount", ctypes.c_uint64),
            ("OtherOperationCount", ctypes.c_uint64),
            ("ReadTransferCount", ctypes.c_uint64),
            ("WriteTransferCount", ctypes.c_uint64),
            ("OtherTransferCount", ctypes.c_uint64),
        ]

    class _EXTENDED(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", _BASIC),
            ("IoInfo", _IO),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    info = _EXTENDED()
    info.BasicLimitInformation.LimitFlags = 0x2000
    kernel32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))
    _win_job_handle = job


def _assign_to_job(proc):
    if sys.platform != "win32" or _win_job_handle is None:
        return
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(0x1FFFFF, False, proc.pid)
    if handle:
        kernel32.AssignProcessToJobObject(_win_job_handle, handle)
        kernel32.CloseHandle(handle)


def _detect_mode():
    app = QtWidgets.QApplication.instance()
    platform = ""
    if app is not None:
        try:
            platform = QtGui.QGuiApplication.platformName().lower()
        except Exception:
            platform = ""
    if platform in ("windows", "xcb"):
        return agent_config.MODE_EMBED
    return agent_config.MODE_OVERLAY


class _ChildSignals(QObject):
    winId = Signal(int)
    exited = Signal(int)
    log = Signal(str)
    ready = Signal()
    focus = Signal(bool)


class _HostEventFilter(QObject):
    _TRACKED = None

    def __init__(self, owner):
        super().__init__()
        self._owner = owner
        if _HostEventFilter._TRACKED is None:
            _HostEventFilter._TRACKED = {
                QtCore.QEvent.Type.Move,
                QtCore.QEvent.Type.Resize,
                QtCore.QEvent.Type.Show,
                QtCore.QEvent.Type.Hide,
                QtCore.QEvent.Type.WindowStateChange,
                QtCore.QEvent.Type.WindowActivate,
                QtCore.QEvent.Type.WindowDeactivate,
                QtCore.QEvent.Type.LayoutRequest,
            }

    def eventFilter(self, obj, event):
        if event.type() in _HostEventFilter._TRACKED:
            self._owner._on_host_event()
        return False


class AgentSidebar:
    def __init__(self):
        self._dock = None
        self._content = None
        self._stack = None
        self._status_label = None
        self._host_widget = None
        self._host_layout = None
        self._container = None
        self._foreign = None
        self._process = None
        self._signals = _ChildSignals()
        self._retry_timer = None
        self._embedded = False
        self._shutting_down = False
        self._toolbar = None

        self._mode = agent_config.MODE_EMBED
        self._child_ready = False
        self._freecad_active = True
        self._agent_active = False
        self._stdin_lock = threading.Lock()
        self._event_filter = None
        self._resync_timer = None
        self._show_timer = None
        self._last_geom = None
        self._last_show = None

        self._signals.winId.connect(self._on_child_winid)
        self._signals.exited.connect(self._on_child_exited)
        self._signals.log.connect(self._on_child_log)
        self._signals.ready.connect(self._on_child_ready)
        self._signals.focus.connect(self._on_child_focus)

    def start(self):
        self._mode = _detect_mode()
        self._build_ui()
        self._launch_child()
        self._register_shutdown_hooks()

    def _main_window(self):
        return FreeCADGui.getMainWindow()

    def _build_ui(self):
        main_window = self._main_window()
        if main_window is None:
            return

        existing = main_window.findChild(
            QtWidgets.QDockWidget, agent_config.DOCK_OBJECT_NAME
        )
        if existing is not None:
            self._dock = existing
            return

        dock = QtWidgets.QDockWidget("Agent", main_window)
        dock.setObjectName(agent_config.DOCK_OBJECT_NAME)
        dock.setAllowedAreas(QtCore.Qt.DockWidgetArea.RightDockWidgetArea)
        dock.setFeatures(
            QtWidgets.QDockWidget.DockWidgetFeature.DockWidgetClosable
            | QtWidgets.QDockWidget.DockWidgetFeature.DockWidgetMovable
        )
        dock.setMinimumWidth(agent_config.MIN_SIDEBAR_WIDTH)

        content = QtWidgets.QWidget(dock)
        content.setMinimumWidth(agent_config.MIN_SIDEBAR_WIDTH)
        outer = QtWidgets.QVBoxLayout(content)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        stack = QtWidgets.QStackedLayout()
        outer.addLayout(stack)

        status = QtWidgets.QLabel("Connecting to the Parashell Agent...")
        status.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        status.setWordWrap(True)
        status.setContentsMargins(16, 16, 16, 16)
        stack.addWidget(status)

        host = QtWidgets.QWidget(content)
        host_layout = QtWidgets.QVBoxLayout(host)
        host_layout.setContentsMargins(0, 0, 0, 0)
        host_layout.setSpacing(0)
        stack.addWidget(host)
        stack.setCurrentWidget(status)

        dock.setWidget(content)
        main_window.addDockWidget(QtCore.Qt.DockWidgetArea.RightDockWidgetArea, dock)
        dock.show()

        self._dock = dock
        self._content = content
        self._stack = stack
        self._status_label = status
        self._host_widget = host
        self._host_layout = host_layout

        try:
            main_window.resizeDocks(
                [dock],
                [agent_config.DEFAULT_SIDEBAR_WIDTH],
                QtCore.Qt.Orientation.Horizontal,
            )
        except Exception:
            dock.resize(agent_config.DEFAULT_SIDEBAR_WIDTH, dock.height())

        self._build_toolbar()

    def _build_toolbar(self):
        main_window = self._main_window()
        if main_window is None or self._dock is None:
            return

        toolbar = main_window.findChild(
            QtWidgets.QToolBar, agent_config.TOOLBAR_OBJECT_NAME
        )
        if toolbar is None:
            toolbar = QtWidgets.QToolBar("Agent", main_window)
            toolbar.setObjectName(agent_config.TOOLBAR_OBJECT_NAME)
            main_window.addToolBar(QtCore.Qt.ToolBarArea.TopToolBarArea, toolbar)

        action = self._dock.toggleViewAction()
        action.setText("Agent")
        action.setToolTip("Show or hide the Parashell Agent sidebar")
        action.setIcon(
            main_window.style().standardIcon(
                QtWidgets.QStyle.StandardPixmap.SP_MessageBoxInformation
            )
        )
        toolbar.addAction(action)
        self._toolbar = toolbar

    def _set_status(self, message):
        if self._status_label is not None:
            self._status_label.setText(message)
        if self._stack is not None and self._status_label is not None:
            self._stack.setCurrentWidget(self._status_label)

    def _launch_child(self):
        if self._shutting_down:
            return

        ps_python = _resolve_ps_python()
        if ps_python is None:
            self._set_status(
                "The Parashell Agent requires the 'ps-plugins' environment, "
                "which could not be located. Install it with pixi to enable the "
                "Agent sidebar."
            )
            FreeCAD.Console.PrintError(
                "Parashell Agent: could not resolve the ps-plugins Python "
                "environment.\n"
            )
            self._schedule_retry()
            return

        bridge_dir = _resolve_bridge_dir()
        if bridge_dir is None:
            self._set_status(
                "The Parashell Agent could not locate the Bridge module. "
                "Ensure the Bridge plugin is installed alongside the Agent."
            )
            FreeCAD.Console.PrintError(
                "Parashell Agent: could not locate the Bridge module directory.\n"
            )
            self._schedule_retry()
            return

        embed_script = os.path.join(_module_dir(), "agent_embed.py")
        if not os.path.isfile(embed_script):
            self._set_status("The Parashell Agent embed script is missing.")
            FreeCAD.Console.PrintError(
                "Parashell Agent: agent_embed.py not found next to InitGui.py.\n"
            )
            return

        cmd = list(ps_python) + [
            embed_script,
            "--agent-url",
            agent_config.agent_url(),
            "--ua-version",
            agent_config.VERSION,
            "--bridge-dir",
            bridge_dir,
            "--width",
            str(agent_config.DEFAULT_SIDEBAR_WIDTH),
            "--mode",
            self._mode,
        ]

        env = os.environ.copy()
        module_dir = _module_dir()
        existing = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = module_dir + (os.pathsep + existing if existing else "")
        if sys.platform.startswith("linux"):
            env["QT_QPA_PLATFORM"] = "xcb"

        popen_kwargs = {
            "cwd": module_dir,
            "env": env,
            "stdin": subprocess.PIPE,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
        }
        if sys.platform == "win32":
            popen_kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW

        _create_win_job()
        try:
            self._process = subprocess.Popen(cmd, **popen_kwargs)
        except Exception as exc:
            self._set_status("Failed to start the Parashell Agent process.")
            FreeCAD.Console.PrintError(
                f"Parashell Agent: failed to launch embed process: {exc}\n"
            )
            self._schedule_retry()
            return

        _assign_to_job(self._process)
        self._set_status("Connecting to the Parashell Agent...")

        reader = threading.Thread(
            target=self._read_stdout, name="agent-embed-stdout", daemon=True
        )
        reader.start()
        err_reader = threading.Thread(
            target=self._read_stderr, name="agent-embed-stderr", daemon=True
        )
        err_reader.start()

        FreeCAD.Console.PrintMessage(
            f"Parashell Agent: embed process started (PID {self._process.pid}).\n"
        )

    def _read_stdout(self):
        proc = self._process
        if proc is None or proc.stdout is None:
            return
        marker = agent_config.WINID_MARKER
        for raw in iter(proc.stdout.readline, b""):
            line = raw.decode("utf-8", errors="replace").strip()
            if not line:
                continue
            if line.startswith(marker):
                value = line[len(marker) :].strip()
                try:
                    self._signals.winId.emit(int(value))
                except ValueError:
                    pass
            elif line == agent_config.EMBED_READY_MARKER:
                self._signals.ready.emit()
            elif line.startswith(agent_config.FOCUS_MARKER):
                value = line[len(agent_config.FOCUS_MARKER) :].strip()
                self._signals.focus.emit(value not in ("0", "false", "False", ""))
            else:
                self._signals.log.emit(line)
        code = proc.wait()
        if not self._shutting_down:
            self._signals.exited.emit(int(code))

    def _read_stderr(self):
        proc = self._process
        if proc is None or proc.stderr is None:
            return
        for raw in iter(proc.stderr.readline, b""):
            line = raw.decode("utf-8", errors="replace").rstrip()
            if line:
                self._signals.log.emit(line)

    def _on_child_winid(self, win_id):
        if self._mode != agent_config.MODE_EMBED:
            return
        if self._embedded or win_id <= 0:
            return
        if self._host_widget is None:
            return
        try:
            foreign = QtGui.QWindow.fromWinId(win_id)
            if foreign is None:
                raise RuntimeError("fromWinId returned no window")
            container = QtWidgets.QWidget.createWindowContainer(
                foreign, self._host_widget
            )
            container.setMinimumWidth(agent_config.MIN_SIDEBAR_WIDTH)
            container.setFocusPolicy(QtCore.Qt.FocusPolicy.StrongFocus)
            self._host_layout.addWidget(container)
            self._foreign = foreign
            self._container = container
            self._embedded = True
            if self._stack is not None:
                self._stack.setCurrentWidget(self._host_widget)
            FreeCAD.Console.PrintMessage(
                "Parashell Agent: sidebar embedded successfully.\n"
            )
        except Exception as exc:
            FreeCAD.Console.PrintError(
                f"Parashell Agent: failed to embed sidebar window: {exc}\n"
            )
            self._set_status("Failed to embed the Parashell Agent window.")

    def _on_child_exited(self, code):
        self._process = None
        self._embedded = False
        self._child_ready = False
        self._agent_active = False
        self._teardown_overlay_tracking()
        if self._container is not None:
            self._container.deleteLater()
            self._container = None
        self._foreign = None
        if self._shutting_down:
            return
        self._set_status("The Parashell Agent stopped. Reconnecting...")
        FreeCAD.Console.PrintWarning(
            f"Parashell Agent: embed process exited with code {code}.\n"
        )
        self._schedule_retry()

    def _on_child_log(self, line):
        FreeCAD.Console.PrintMessage(f"Parashell Agent: {line}\n")

    def _on_child_ready(self):
        if self._mode != agent_config.MODE_OVERLAY:
            return
        self._child_ready = True
        self._install_overlay_tracking()
        if self._stack is not None and self._host_widget is not None:
            self._stack.setCurrentWidget(self._host_widget)
        self._push_geometry(force=True)
        self._recompute_visibility()
        FreeCAD.Console.PrintMessage("Parashell Agent: overlay sidebar active.\n")

    def _on_child_focus(self, active):
        self._agent_active = bool(active)
        self._recompute_visibility()

    def _on_app_state(self, app_state):
        self._freecad_active = app_state == QtCore.Qt.ApplicationState.ApplicationActive
        self._recompute_visibility()

    def _on_host_event(self):
        if self._mode != agent_config.MODE_OVERLAY or not self._child_ready:
            return
        self._push_geometry()
        self._recompute_visibility()

    def _install_overlay_tracking(self):
        main_window = self._main_window()
        if main_window is None or self._event_filter is not None:
            return

        self._event_filter = _HostEventFilter(self)
        main_window.installEventFilter(self._event_filter)
        if self._dock is not None:
            self._dock.installEventFilter(self._event_filter)
            try:
                self._dock.visibilityChanged.connect(self._on_host_event)
                self._dock.topLevelChanged.connect(self._on_host_event)
                self._dock.dockLocationChanged.connect(self._on_host_event)
            except Exception:
                pass
        if self._host_widget is not None:
            self._host_widget.installEventFilter(self._event_filter)

        app = QtWidgets.QApplication.instance()
        if app is not None:
            try:
                app.applicationStateChanged.connect(self._on_app_state)
                self._freecad_active = (
                    app.applicationState()
                    == QtCore.Qt.ApplicationState.ApplicationActive
                )
            except Exception:
                pass

        self._resync_timer = QtCore.QTimer()
        self._resync_timer.setInterval(200)
        self._resync_timer.timeout.connect(self._on_resync_tick)
        self._resync_timer.start()

    def _on_resync_tick(self):
        if self._mode != agent_config.MODE_OVERLAY or not self._child_ready:
            return
        self._push_geometry()
        self._recompute_visibility()

    def _overlay_geometry(self):
        host = self._host_widget
        if host is None or not host.isVisible():
            return None
        top_left = host.mapToGlobal(QtCore.QPoint(0, 0))
        size = host.size()
        if size.width() <= 0 or size.height() <= 0:
            return None
        return (top_left.x(), top_left.y(), size.width(), size.height())

    def _push_geometry(self, force=False):
        geom = self._overlay_geometry()
        if geom is None:
            return
        if not force and geom == self._last_geom:
            return
        self._last_geom = geom
        self._send_to_child(
            "%s%d,%d,%d,%d"
            % (agent_config.GEOM_MARKER, geom[0], geom[1], geom[2], geom[3])
        )

    def _visibility_desired(self):
        if not self._child_ready:
            return False
        dock = self._dock
        main_window = self._main_window()
        if dock is None or main_window is None:
            return False
        if not dock.isVisible() or dock.isMinimized():
            return False
        if main_window.isMinimized() or not main_window.isVisible():
            return False
        host_geom = self._overlay_geometry()
        if host_geom is None:
            return False
        return self._freecad_active or self._agent_active

    def _recompute_visibility(self):
        if self._mode != agent_config.MODE_OVERLAY:
            return
        if self._show_timer is None:
            self._show_timer = QtCore.QTimer()
            self._show_timer.setSingleShot(True)
            self._show_timer.timeout.connect(self._apply_visibility)
        self._show_timer.start(120)

    def _apply_visibility(self):
        desired = self._visibility_desired()
        if desired == self._last_show:
            return
        self._last_show = desired
        if desired:
            self._push_geometry(force=True)
        self._send_to_child(agent_config.SHOW_MARKER + ("1" if desired else "0"))

    def _send_to_child(self, line):
        proc = self._process
        if proc is None or proc.stdin is None:
            return
        data = (line + "\n").encode("utf-8")
        with self._stdin_lock:
            try:
                proc.stdin.write(data)
                proc.stdin.flush()
            except (BrokenPipeError, ValueError, OSError):
                pass

    def _teardown_overlay_tracking(self):
        if self._resync_timer is not None:
            self._resync_timer.stop()
            self._resync_timer = None
        if self._show_timer is not None:
            self._show_timer.stop()
            self._show_timer = None
        app = QtWidgets.QApplication.instance()
        if app is not None:
            try:
                app.applicationStateChanged.disconnect(self._on_app_state)
            except Exception:
                pass
        if self._event_filter is not None:
            main_window = self._main_window()
            if main_window is not None:
                main_window.removeEventFilter(self._event_filter)
            if self._dock is not None:
                self._dock.removeEventFilter(self._event_filter)
            if self._host_widget is not None:
                self._host_widget.removeEventFilter(self._event_filter)
            self._event_filter = None
        self._last_geom = None
        self._last_show = None

    def _schedule_retry(self):
        if self._shutting_down:
            return
        if self._retry_timer is None:
            self._retry_timer = QtCore.QTimer()
            self._retry_timer.setSingleShot(True)
            self._retry_timer.timeout.connect(self._launch_child)
        self._retry_timer.start(5000)

    def _register_shutdown_hooks(self):
        atexit.register(self.shutdown)
        app = QtWidgets.QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.shutdown)

    def shutdown(self):
        if self._shutting_down:
            return
        self._shutting_down = True
        if self._retry_timer is not None:
            self._retry_timer.stop()
        self._teardown_overlay_tracking()
        proc = self._process
        if proc is not None:
            try:
                if proc.stdin is not None:
                    proc.stdin.close()
            except Exception:
                pass
            try:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait(timeout=3)
            except Exception:
                pass
        self._process = None


def _start():
    global _singleton
    if _singleton is not None:
        return
    if FreeCADGui.getMainWindow() is None:
        QtCore.QTimer.singleShot(500, _start)
        return
    _singleton = AgentSidebar()
    _singleton.start()


QtCore.QTimer.singleShot(1000, _start)
