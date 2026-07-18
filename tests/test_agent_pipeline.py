from __future__ import annotations

import importlib
import json
import os
import re
import sys
import threading
import types
import urllib.parse
from pathlib import Path

import pytest

from parashell_test_support import (
    AGENT_DIR,
    MODULE_SOURCE,
    REPO_ROOT,
    load_module_from_path,
)

AGENT_SOURCE_FILES = sorted((MODULE_SOURCE / "agent").glob("*.py"))
SENSITIVE_AUTH_KEYS = (
    "access_token",
    "refreshToken",
    "refresh_token",
    "idToken",
    "id_token",
    "token",
)
REQUIRED_CHROMIUM_FLAGS = (
    "--disable-gpu-compositing",
    "--disable-background-timer-throttling",
    "--disable-renderer-backgrounding",
    "--disable-backgrounding-occluded-windows",
)


class _SignalInstance:
    def __init__(self) -> None:
        self._slots = []
        self.emitted = []

    def connect(self, slot, *args, **kwargs):
        self._slots.append(slot)

    def disconnect(self, slot):
        self._slots.remove(slot)

    def emit(self, *args):
        self.emitted.append(args)
        for slot in list(self._slots):
            slot(*args)


class _SignalDescriptor:
    def __init__(self, *args, **kwargs) -> None:
        self._name = f"_signal_{id(self)}"

    def __get__(self, instance, owner):
        if instance is None:
            return self
        signal = instance.__dict__.get(self._name)
        if signal is None:
            signal = _SignalInstance()
            instance.__dict__[self._name] = signal
        return signal


class _QObject:
    def __init__(self, parent=None) -> None:
        self.parent = parent


class _QUrl:
    _SCHEME_RE = re.compile(r"^([a-zA-Z][a-zA-Z0-9+.\-]*):")

    def __init__(self, value: str) -> None:
        self.value = value
        match = self._SCHEME_RE.match(value)
        if match:
            self._scheme = match.group(1).lower()
            remainder = value[match.end() :]
            if remainder.startswith("//"):
                authority = urllib.parse.urlsplit("//" + remainder[2:])
                self._host = authority.hostname or ""
                self._port = authority.port
            else:
                self._host = ""
                self._port = None
        else:
            parsed = urllib.parse.urlsplit("//" + value, scheme="")
            self._scheme = parsed.scheme
            self._host = parsed.hostname or ""
            self._port = parsed.port

    def scheme(self) -> str:
        return self._scheme

    def host(self) -> str:
        return self._host

    def port(self, default: int = -1) -> int:
        return self._port if self._port is not None else default

    def toString(self) -> str:
        return self.value


@pytest.fixture()
def pyside_stubs(monkeypatch: pytest.MonkeyPatch):
    opened_urls = []
    pyside6 = types.ModuleType("PySide6")
    qtcore = types.ModuleType("PySide6.QtCore")
    qtgui = types.ModuleType("PySide6.QtGui")
    qtwidgets = types.ModuleType("PySide6.QtWidgets")
    qtwebchannel = types.ModuleType("PySide6.QtWebChannel")
    qtwebenginecore = types.ModuleType("PySide6.QtWebEngineCore")
    qtwebenginewidgets = types.ModuleType("PySide6.QtWebEngineWidgets")
    qtcore.QObject = _QObject
    qtcore.Signal = _SignalDescriptor
    qtcore.Slot = lambda *args, **kwargs: (lambda func: func)
    qtcore.QUrl = _QUrl
    qtcore.Qt = types.SimpleNamespace(
        ConnectionType=types.SimpleNamespace(QueuedConnection=object()),
        DockWidgetArea=types.SimpleNamespace(RightDockWidgetArea=object()),
        AlignmentFlag=types.SimpleNamespace(AlignCenter=object()),
        ToolBarArea=types.SimpleNamespace(TopToolBarArea=object()),
        Orientation=types.SimpleNamespace(Horizontal=object()),
    )
    qtcore.QTimer = types.SimpleNamespace(singleShot=lambda *args, **kwargs: None)
    qtgui.QDesktopServices = types.SimpleNamespace(
        openUrl=lambda url: opened_urls.append(url.value)
    )

    class _Widget(_QObject):
        def setMinimumWidth(self, *args):
            pass

        def setContentsMargins(self, *args):
            pass

        def setSpacing(self, *args):
            pass

        def addWidget(self, *args):
            pass

        def setPage(self, *args):
            pass

        def closeEvent(self, *args):
            pass

    class _Page(_QObject):
        def __init__(self, profile=None, parent=None):
            super().__init__(parent)
            self.profile = profile

        def setWebChannel(self, *args):
            pass

        def settings(self):
            return types.SimpleNamespace(setAttribute=lambda *args: None)

        def scripts(self):
            return types.SimpleNamespace(insert=lambda *args: None)

        def load(self, *args):
            pass

        def acceptNavigationRequest(self, url, nav_type, is_main_frame):
            return True

        def createWindow(self, window_type):
            return object()

        def javaScriptConsoleMessage(self, *args):
            pass

    class _Script:
        def setName(self, *args):
            pass

        def setInjectionPoint(self, *args):
            pass

        def setWorldId(self, *args):
            pass

        def setRunsOnSubFrames(self, *args):
            pass

        def setSourceCode(self, *args):
            pass

    class _Profile(_QObject):
        def setHttpUserAgent(self, *args):
            pass

    class _Channel(_QObject):
        def registerObject(self, *args):
            pass

    qtwidgets.QWidget = _Widget
    qtwidgets.QVBoxLayout = _Widget
    qtwidgets.QApplication = types.SimpleNamespace(instance=lambda: None)
    qtwebchannel.QWebChannel = _Channel
    qtwebenginecore.QWebEnginePage = _Page
    qtwebenginecore.QWebEnginePage.NavigationType = types.SimpleNamespace(
        NavigationTypeLinkClicked=0,
        NavigationTypeTyped=1,
        NavigationTypeRedirect=5,
    )
    qtwebenginecore.QWebEngineProfile = _Profile
    qtwebenginecore.QWebEngineScript = _Script
    qtwebenginecore.QWebEngineSettings = types.SimpleNamespace(
        WebAttribute=types.SimpleNamespace(
            JavascriptEnabled=1, LocalStorageEnabled=2, ScrollAnimatorEnabled=3
        )
    )
    qtwebenginecore.QWebEngineScript.InjectionPoint = types.SimpleNamespace(
        DocumentCreation=1
    )
    qtwebenginecore.QWebEngineScript.ScriptWorldId = types.SimpleNamespace(MainWorld=1)
    qtwebenginewidgets.QWebEngineView = _Widget
    pyside6.QtCore = qtcore
    pyside6.QtGui = qtgui
    pyside6.QtWidgets = qtwidgets
    for name, module in {
        "PySide6": pyside6,
        "PySide6.QtCore": qtcore,
        "PySide6.QtGui": qtgui,
        "PySide6.QtWidgets": qtwidgets,
        "PySide6.QtWebChannel": qtwebchannel,
        "PySide6.QtWebEngineCore": qtwebenginecore,
        "PySide6.QtWebEngineWidgets": qtwebenginewidgets,
    }.items():
        monkeypatch.setitem(sys.modules, name, module)
    return opened_urls


def import_agent_module(module_name: str):
    sys.modules.pop(module_name, None)
    return importlib.import_module(module_name)


def fresh_agent_core(monkeypatch: pytest.MonkeyPatch, pyside_stubs):
    agent_core = load_module_from_path(
        "agent_core_under_test", AGENT_DIR / "agent_core.py"
    )

    class DummyMessage:
        @classmethod
        def model_validate_json(cls, text):
            payload = json.loads(text)
            if not isinstance(payload, dict) or payload.get("jsonrpc") != "2.0":
                raise ValueError("invalid JSON-RPC envelope")
            return payload

    class DummySessionMessage:
        def __init__(self, message):
            self.message = message

    monkeypatch.setattr(
        agent_core.mcp_types, "JSONRPCMessage", DummyMessage, raising=False
    )
    monkeypatch.setattr(agent_core, "SessionMessage", DummySessionMessage)
    return agent_core


def make_unstarted_bridge(agent_core):
    bridge = object.__new__(agent_core.McpInProcessBridge)
    bridge._stopped = False
    bridge._pending = []
    bridge._pending_lock = threading.Lock()
    bridge._flushed = False
    bridge._loop = None
    bridge._read_writer = None
    bridge._cancel_scope = None
    bridge._relay_stderr = _SignalInstance()
    return bridge


def fresh_initgui(monkeypatch: pytest.MonkeyPatch, pyside_stubs):
    messages = {"warnings": [], "errors": [], "messages": []}
    freecad = types.ModuleType("FreeCAD")
    freecad.Console = types.SimpleNamespace(
        PrintWarning=messages["warnings"].append,
        PrintError=messages["errors"].append,
        PrintMessage=messages["messages"].append,
    )
    freecad.getUserAppDataDir = lambda: ""
    freecad.getResourceDir = lambda: ""
    freecad.getHomePath = lambda: ""
    freecadgui = types.ModuleType("FreeCADGui")
    freecadgui.getMainWindow = lambda: None
    telemetry = types.ModuleType("parashell_telemetry")
    telemetry.install = lambda component: True
    telemetry.capture_exception = lambda error: messages.setdefault(
        "exceptions", []
    ).append(error)
    telemetry.capture_message = lambda message, **kwargs: messages.setdefault(
        "telemetry", []
    ).append((message, kwargs))
    monkeypatch.setitem(sys.modules, "FreeCAD", freecad)
    monkeypatch.setitem(sys.modules, "FreeCADGui", freecadgui)
    monkeypatch.setitem(sys.modules, "parashell_telemetry", telemetry)
    module = load_module_from_path("agent_initgui_under_test", AGENT_DIR / "InitGui.py")
    return module, messages, freecad


def test_agent_source_suite_discovers_all_runtime_modules() -> None:
    assert [path.name for path in AGENT_SOURCE_FILES] == [
        "Init.py",
        "InitGui.py",
        "__init__.py",
        "agent_config.py",
        "agent_core.py",
        "ags.py",
        "hostcontrol.py",
        "parashell_telemetry.py",
    ]


@pytest.mark.parametrize("source_file", AGENT_SOURCE_FILES, ids=lambda path: path.name)
def test_agent_source_modules_compile(source_file: Path) -> None:
    compile(source_file.read_text(encoding="utf-8"), str(source_file), "exec")


LOOPBACK_HOST_CASES = [
    (f"127.0.{octet // 256}.{octet % 256}:8080", True) for octet in range(256)
] + [
    ("localhost:3000", True),
    ("http://localhost:3000", True),
    ("https://localhost", True),
    ("[::1]:8080", True),
    ("::1", False),
    ("0.0.0.0", False),
    ("10.0.0.1", False),
    ("172.16.0.1", False),
    ("192.168.1.10", False),
    ("app.parashell.cloud", False),
    ("https://app.parashell.cloud", False),
    ("", False),
]


@pytest.mark.parametrize(("host", "expected"), LOOPBACK_HOST_CASES)
def test_agent_config_loopback_detection_covers_loopback_range(
    host: str, expected: bool
) -> None:
    agent_config = import_agent_module("agent_config")
    assert agent_config.is_loopback_url(host) is expected


SERVICE_URL_CASES = [
    ("localhost:3000", "http://localhost:3000"),
    ("127.0.0.1:8080", "http://127.0.0.1:8080"),
    ("[::1]:8080", "http://[::1]:8080"),
    ("app.parashell.cloud/", "https://app.parashell.cloud"),
    ("https://app.parashell.cloud/", "https://app.parashell.cloud"),
    ("http://example.test/path/", "http://example.test/path"),
] + [
    (f"service-{index}.parashell.cloud/", f"https://service-{index}.parashell.cloud")
    for index in range(100)
]


@pytest.mark.parametrize(("host", "expected"), SERVICE_URL_CASES)
def test_agent_config_service_url_normalization(host: str, expected: str) -> None:
    agent_config = import_agent_module("agent_config")
    assert agent_config._service_url(host) == expected


@pytest.mark.parametrize(
    ("service_id", "host", "expected"),
    [
        ("elo", "localhost:4100", "http://localhost:4100"),
        ("app", "app.parashell.cloud", "https://app.parashell.cloud"),
    ],
)
def test_agent_config_discovers_and_caches_services(
    monkeypatch: pytest.MonkeyPatch, service_id: str, host: str, expected: str
) -> None:
    agent_config = import_agent_module("agent_config")
    calls = []
    monkeypatch.setattr(
        agent_config.hostcontrol,
        "fetch_service",
        lambda sid, ua: calls.append((sid, ua)) or {"host": host},
    )
    if service_id == "elo":
        assert agent_config.discover_eloader_url(force=True) == expected
        assert agent_config.discover_eloader_url() == expected
    else:
        assert agent_config.discover_webapp_url(force=True) == expected
        assert agent_config.discover_webapp_url() == expected
    assert calls == [(service_id, agent_config.user_agent())]


@pytest.mark.parametrize(
    "bad_service", [{}, {"host": ""}, {"host": None}, {"host": 42}]
)
def test_agent_config_rejects_services_without_valid_hosts(
    monkeypatch: pytest.MonkeyPatch, bad_service: dict
) -> None:
    agent_config = import_agent_module("agent_config")
    monkeypatch.setattr(
        agent_config.hostcontrol,
        "fetch_service",
        lambda service_id, user_agent: bad_service,
    )
    with pytest.raises(ValueError, match="has no host"):
        agent_config.discover_eloader_url(force=True)


@pytest.mark.parametrize("payload", [None, "", "session", "{}"])
def test_agent_auth_bridge_current_round_trips_payloads(pyside_stubs, payload) -> None:
    ags = import_agent_module("ags")
    bridge = ags.AgentAuthBridge()
    bridge.set_session(payload)
    assert bridge.current() == (payload or "")


SANITIZER_CASES = (
    [({key: "secret", "safe": "visible"}, key) for key in SENSITIVE_AUTH_KEYS]
    + [
        ({"nested": {key: "secret", "safe": "visible"}}, key)
        for key in SENSITIVE_AUTH_KEYS
    ]
    + [
        ({"items": [{key: "secret", "safe": index}]}, key)
        for index in range(60)
        for key in SENSITIVE_AUTH_KEYS
    ]
)


@pytest.mark.parametrize(("payload", "sensitive_key"), SANITIZER_CASES)
def test_agent_auth_payload_sanitizer_removes_sensitive_keys_at_every_depth(
    pyside_stubs, payload, sensitive_key: str
) -> None:
    ags = import_agent_module("ags")
    sanitized = ags._sanitize_auth_payload(payload)
    encoded = json.dumps(sanitized)
    assert sensitive_key not in encoded
    assert "secret" not in encoded
    assert "safe" in encoded


def test_agent_auth_poller_serializes_sanitized_payload_and_recovers_from_errors(
    pyside_stubs,
) -> None:
    ags = import_agent_module("ags")
    bridge = ags.AgentAuthBridge()
    payloads = iter(
        [
            {"access_token": "secret", "user": {"email": "ada@example.com"}},
            RuntimeError("provider failed"),
        ]
    )

    poller = ags._AuthPoller(bridge, lambda: None)

    def provider():
        payload = next(payloads)
        if isinstance(payload, Exception):
            poller._stop.set()
            raise payload
        return payload

    poller._provider = provider
    waits = []
    original_wait = poller._stop.wait

    def wait(timeout):
        waits.append(timeout)
        return original_wait(0)

    poller._stop.wait = wait
    poller._run()
    assert bridge.current() == ""
    assert waits == [2.0, 2.0]


@pytest.mark.parametrize("arg", [None, "str", "object"])
def test_agent_signal_forwarder_connects_for_supported_argument_types(
    pyside_stubs, arg
) -> None:
    ags = import_agent_module("ags")
    signal = _SignalInstance()
    seen = []
    forwarder = ags.connect(
        signal, lambda *values: seen.extend(values or ["called"]), arg=arg
    )
    signal.emit("value") if arg else signal.emit()
    assert seen == (["called"] if arg is None else ["value"])
    forwarder.disconnect()
    signal.emit("after") if arg else signal.emit()
    assert seen == (["called"] if arg is None else ["value"])


def test_agent_signal_forwarder_rejects_unsupported_argument_types(
    pyside_stubs,
) -> None:
    ags = import_agent_module("ags")
    with pytest.raises(ValueError, match="Unsupported Agent signal argument type"):
        ags.connect(_SignalInstance(), lambda: None, arg="bytes")


def test_agent_account_bridge_opens_resolved_url(pyside_stubs) -> None:
    ags = import_agent_module("ags")
    account = ags.AgentAccountBridge(lambda: "https://account.example.test")
    account._resolve_and_open()
    assert pyside_stubs == ["https://account.example.test"]


def test_agent_account_bridge_swallows_url_provider_errors(pyside_stubs) -> None:
    ags = import_agent_module("ags")
    account = ags.AgentAccountBridge(
        lambda: (_ for _ in ()).throw(RuntimeError("boom"))
    )
    account._resolve_and_open()
    assert pyside_stubs == []


@pytest.mark.parametrize("status", [200, 201, 204])
def test_hostcontrol_fetch_document_accepts_success_statuses(
    monkeypatch: pytest.MonkeyPatch, status: int
) -> None:
    hostcontrol = import_agent_module("hostcontrol")

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self):
            return b'{"schema": 1, "services": {}}'

        def getcode(self):
            return status

    monkeypatch.setattr(
        hostcontrol.urllib.request, "urlopen", lambda *args, **kwargs: Response()
    )
    monkeypatch.setattr(hostcontrol, "device_id", lambda: "device")
    assert hostcontrol.fetch_document("ua") == {"schema": 1, "services": {}}


BAD_HOSTCONTROL_BODIES = [
    "{}",
    "[]",
    '{"schema": 2}',
    "not-json",
]


@pytest.mark.parametrize("body", BAD_HOSTCONTROL_BODIES)
def test_hostcontrol_fetch_document_rejects_bad_documents(
    monkeypatch: pytest.MonkeyPatch, body: str
) -> None:
    hostcontrol = import_agent_module("hostcontrol")
    hostcontrol._killed = False

    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self):
            return body.encode()

    monkeypatch.setattr(
        hostcontrol.urllib.request, "urlopen", lambda *args, **kwargs: Response()
    )
    monkeypatch.setattr(hostcontrol, "device_id", lambda: "device")
    with pytest.raises(hostcontrol.HostControlError):
        hostcontrol.fetch_document("ua")
    assert hostcontrol.is_killed() is True


@pytest.mark.parametrize(
    ("services", "service_id", "expected"),
    [
        ({"elo": {"host": "localhost:4100"}}, "elo", {"host": "localhost:4100"}),
        (
            {"app": {"host": "app.parashell.cloud"}},
            "app",
            {"host": "app.parashell.cloud"},
        ),
    ],
)
def test_hostcontrol_fetch_service_returns_requested_service(
    monkeypatch: pytest.MonkeyPatch, services: dict, service_id: str, expected: dict
) -> None:
    hostcontrol = import_agent_module("hostcontrol")
    monkeypatch.setattr(
        hostcontrol,
        "fetch_document",
        lambda user_agent: {"schema": 1, "services": services},
    )
    assert hostcontrol.fetch_service(service_id, "ua") == expected


@pytest.mark.parametrize("document", [{"services": []}, {"services": {}}, {}])
def test_hostcontrol_fetch_service_rejects_missing_services(
    monkeypatch: pytest.MonkeyPatch, document: dict
) -> None:
    hostcontrol = import_agent_module("hostcontrol")
    monkeypatch.setattr(hostcontrol, "fetch_document", lambda user_agent: document)
    with pytest.raises(hostcontrol.HostControlError):
        hostcontrol.fetch_service("elo", "ua")


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, None),
        ("0", False),
        ("false", False),
        ("no", False),
        ("off", False),
        ("1", True),
        ("yes", True),
    ],
)
def test_telemetry_environment_consent(
    monkeypatch: pytest.MonkeyPatch, value, expected
) -> None:
    telemetry = load_module_from_path(
        "agent_telemetry_under_test", AGENT_DIR / "parashell_telemetry.py"
    )
    if value is None:
        monkeypatch.delenv(telemetry.TELEMETRY_ENV_VAR, raising=False)
    else:
        monkeypatch.setenv(telemetry.TELEMETRY_ENV_VAR, value)
    assert telemetry._consent_from_environment() is expected


@pytest.mark.parametrize("component", ["Agent", "Bridge", "Auth"])
def test_telemetry_install_is_safe_when_disabled(
    monkeypatch: pytest.MonkeyPatch, component: str
) -> None:
    telemetry = load_module_from_path(
        f"agent_telemetry_{component}", AGENT_DIR / "parashell_telemetry.py"
    )
    monkeypatch.setenv(telemetry.TELEMETRY_ENV_VAR, "0")
    assert telemetry.install(component) is False
    assert component in telemetry._components


def test_agent_init_installs_required_chromium_flags_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    messages = []
    freecad = types.ModuleType("FreeCAD")
    freecad.Console = types.SimpleNamespace(PrintMessage=messages.append)
    telemetry = types.ModuleType("parashell_telemetry")
    telemetry.install = lambda component: True
    monkeypatch.setitem(sys.modules, "FreeCAD", freecad)
    monkeypatch.setitem(sys.modules, "parashell_telemetry", telemetry)
    monkeypatch.setenv("QTWEBENGINE_CHROMIUM_FLAGS", "--existing")
    load_module_from_path("agent_init_under_test", AGENT_DIR / "Init.py")
    flags = os.environ["QTWEBENGINE_CHROMIUM_FLAGS"].split()
    assert flags.count("--existing") == 1
    for flag in REQUIRED_CHROMIUM_FLAGS:
        assert flags.count(flag) == 1
    assert messages == ["Parashell Agent plugin loaded.\n"]


def test_agent_initgui_has_module_detects_python_and_binary_modules(
    monkeypatch: pytest.MonkeyPatch, pyside_stubs, tmp_path: Path
) -> None:
    initgui, _messages, _freecad = fresh_initgui(monkeypatch, pyside_stubs)
    module_dir = tmp_path / "bridge"
    module_dir.mkdir()
    assert initgui._has_module(str(module_dir), "bridge") is False
    for filename in (
        "bridge.py",
        "bridge.cpython-311-x86_64-linux-gnu.so",
        "bridge.cp311-win_amd64.pyd",
    ):
        path = module_dir / filename
        path.write_text("", encoding="utf-8")
        assert initgui._has_module(str(module_dir), "bridge") is True
        path.unlink()


def test_agent_initgui_sibling_dir_matches_case_insensitively(
    monkeypatch: pytest.MonkeyPatch, pyside_stubs, tmp_path: Path
) -> None:
    initgui, _messages, _freecad = fresh_initgui(monkeypatch, pyside_stubs)
    bridge_dir = tmp_path / "Bridge"
    bridge_dir.mkdir()
    monkeypatch.setattr(initgui, "_module_root", lambda: str(tmp_path))
    assert initgui._sibling_dir("bridge") == str(bridge_dir)


def test_agent_initgui_resolve_bridge_dir_prefers_sibling_bridge(
    monkeypatch: pytest.MonkeyPatch, pyside_stubs, tmp_path: Path
) -> None:
    initgui, _messages, _freecad = fresh_initgui(monkeypatch, pyside_stubs)
    bridge_dir = tmp_path / "bridge"
    bridge_dir.mkdir()
    (bridge_dir / "bridge.py").write_text("", encoding="utf-8")
    monkeypatch.setattr(initgui, "_module_root", lambda: str(tmp_path))
    assert initgui._resolve_bridge_dir() == str(bridge_dir)


@pytest.mark.parametrize(
    "getter", ["getUserAppDataDir", "getResourceDir", "getHomePath"]
)
def test_agent_initgui_resolve_bridge_dir_uses_freecad_mod_locations(
    monkeypatch: pytest.MonkeyPatch, pyside_stubs, tmp_path: Path, getter: str
) -> None:
    initgui, _messages, freecad = fresh_initgui(monkeypatch, pyside_stubs)
    bridge_dir = tmp_path / "Mod" / "bridge"
    bridge_dir.mkdir(parents=True)
    (bridge_dir / "bridge.py").write_text("", encoding="utf-8")
    monkeypatch.setattr(initgui, "_module_root", lambda: str(tmp_path / "missing"))
    for candidate in ("getUserAppDataDir", "getResourceDir", "getHomePath"):
        setattr(freecad, candidate, lambda: "")
    setattr(freecad, getter, lambda: str(tmp_path))
    assert initgui._resolve_bridge_dir() == str(bridge_dir)


def test_agent_initgui_auth_provider_returns_minimal_signed_in_session(
    monkeypatch: pytest.MonkeyPatch, pyside_stubs
) -> None:
    initgui, _messages, _freecad = fresh_initgui(monkeypatch, pyside_stubs)
    auth_core = types.ModuleType("auth_core")
    auth_core.is_signed_in = lambda: True
    auth_core.valid_access_token = lambda: "access-token"
    auth_core.current_session = lambda: {
        "user": {
            "sub": "user_123",
            "email": "ada@example.com",
            "name": "Ada",
            "profile_picture_url": "https://cdn.example/avatar.png",
            "ignored": "not forwarded",
        }
    }
    monkeypatch.setitem(sys.modules, "auth_core", auth_core)
    initgui._auth_core_cache = None
    provider = initgui._build_auth_provider()
    assert provider() == {
        "accessToken": "access-token",
        "user": {
            "sub": "user_123",
            "email": "ada@example.com",
            "name": "Ada",
            "profilePictureUrl": "https://cdn.example/avatar.png",
        },
    }


@pytest.mark.parametrize(
    ("signed_in", "token", "session", "expected"),
    [
        (False, "access-token", {"user": {"email": "ada@example.com"}}, None),
        (True, "", {"user": {"email": "ada@example.com"}}, None),
        (
            True,
            "access-token",
            None,
            {"sub": "", "email": "", "name": "", "profilePictureUrl": ""},
        ),
    ],
)
def test_agent_initgui_auth_provider_handles_missing_auth_states(
    monkeypatch: pytest.MonkeyPatch,
    pyside_stubs,
    signed_in: bool,
    token: str,
    session,
    expected,
) -> None:
    initgui, _messages, _freecad = fresh_initgui(monkeypatch, pyside_stubs)
    auth_core = types.ModuleType("auth_core")
    auth_core.is_signed_in = lambda: signed_in
    auth_core.valid_access_token = lambda: token
    auth_core.current_session = lambda: session
    monkeypatch.setitem(sys.modules, "auth_core", auth_core)
    initgui._auth_core_cache = None
    result = initgui._build_auth_provider()()
    if expected is None:
        assert result is None
    else:
        assert result == {"accessToken": token, "user": expected}


def test_agent_initgui_auth_provider_warns_once_when_auth_core_missing(
    monkeypatch: pytest.MonkeyPatch, pyside_stubs
) -> None:
    initgui, messages, _freecad = fresh_initgui(monkeypatch, pyside_stubs)
    monkeypatch.setattr(initgui, "_resolve_auth_core", lambda: None)
    initgui._last_auth_import_error[0] = RuntimeError("auth unavailable")
    initgui._auth_core_cache = None
    initgui._auth_warning_printed = False
    provider = initgui._build_auth_provider()
    assert provider() is None
    assert provider() is None
    assert len(messages["warnings"]) == 1
    assert "Auth module not found" in messages["warnings"][0]


def test_agent_initgui_account_url_provider_reports_errors(
    monkeypatch: pytest.MonkeyPatch, pyside_stubs
) -> None:
    initgui, messages, _freecad = fresh_initgui(monkeypatch, pyside_stubs)
    monkeypatch.setattr(
        initgui.agent_config,
        "webapp_url",
        lambda: (_ for _ in ()).throw(RuntimeError("missing app service")),
    )
    assert initgui._build_account_url_provider()() == ""
    assert "failed to resolve webapp URL" in messages["errors"][0]
    assert messages["exceptions"]


MCP_PAYLOAD_CASES = [
    json.dumps({"jsonrpc": "2.0", "id": index, "method": method, "params": params})
    for index, method in enumerate(
        f"agent/{verb}/{subject}"
        for verb in ("ping", "read", "write", "cancel", "notify")
        for subject in ("status", "document", "selection", "viewport", "tool")
    )
    for params in (
        {},
        {"requestId": index},
        {"nested": {"index": index, "values": [1, 2, 3]}},
        {"text": "x" * (index % 17)},
    )
]


@pytest.mark.parametrize("payload", MCP_PAYLOAD_CASES)
def test_agent_mcp_payload_pipeline_buffers_distinct_valid_messages(
    monkeypatch: pytest.MonkeyPatch, pyside_stubs, payload: str
) -> None:
    agent_core = fresh_agent_core(monkeypatch, pyside_stubs)
    bridge = make_unstarted_bridge(agent_core)
    bridge.send(payload)
    assert len(bridge._pending) == 1
    assert bridge._pending[0].message == json.loads(payload)
    assert bridge._relay_stderr.emitted == []


@pytest.mark.parametrize(
    "payload",
    ["", "not-json", "[]", "{}", json.dumps({"jsonrpc": "1.0", "method": "ping"})],
)
def test_agent_mcp_payload_pipeline_rejects_invalid_messages(
    monkeypatch: pytest.MonkeyPatch, pyside_stubs, payload: str
) -> None:
    agent_core = fresh_agent_core(monkeypatch, pyside_stubs)
    bridge = make_unstarted_bridge(agent_core)
    bridge.send(payload)
    assert bridge._pending == []
    assert bridge._relay_stderr.emitted
    assert "discarding invalid MCP payload" in bridge._relay_stderr.emitted[0][0]


def test_agent_mcp_flush_pending_delivers_messages_and_marks_flushed(
    monkeypatch: pytest.MonkeyPatch, pyside_stubs
) -> None:
    agent_core = fresh_agent_core(monkeypatch, pyside_stubs)
    bridge = make_unstarted_bridge(agent_core)
    bridge.send(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}))
    delivered = []
    writer = types.SimpleNamespace(send_nowait=delivered.append)
    bridge._flush_pending(writer)
    assert len(delivered) == 1
    assert delivered[0].message == {"jsonrpc": "2.0", "id": 1, "method": "ping"}
    assert bridge._pending == []
    assert bridge._flushed is True


def test_agent_mcp_shutdown_is_idempotent_and_cancels_running_scope(
    monkeypatch: pytest.MonkeyPatch, pyside_stubs
) -> None:
    agent_core = fresh_agent_core(monkeypatch, pyside_stubs)
    bridge = make_unstarted_bridge(agent_core)
    cancelled = []
    bridge._cancel_scope = types.SimpleNamespace(cancel=lambda: cancelled.append(True))
    bridge._loop = types.SimpleNamespace(
        call_soon_threadsafe=lambda callback: callback()
    )
    bridge.shutdown()
    bridge.shutdown()
    assert bridge._stopped is True
    assert cancelled == [True]


ORIGIN_KEY_CASES = [
    ("https://elo.parashell.cloud", "https://elo.parashell.cloud:443"),
    ("https://elo.parashell.cloud/embed", "https://elo.parashell.cloud:443"),
    ("http://localhost:4100", "http://localhost:4100"),
    ("http://localhost:4100/", "http://localhost:4100"),
    ("https://elo.parashell.cloud:8443/x", "https://elo.parashell.cloud:8443"),
]


@pytest.mark.parametrize(("url", "expected"), ORIGIN_KEY_CASES)
def test_agent_origin_key_normalizes_scheme_host_and_default_port(
    monkeypatch: pytest.MonkeyPatch, pyside_stubs, url: str, expected: str
) -> None:
    agent_core = fresh_agent_core(monkeypatch, pyside_stubs)
    assert agent_core._origin_key(agent_core.QUrl(url)) == expected


OFF_ORIGIN_MAIN_FRAME_CASES = [
    "https://evil.example.test/phish",
    "http://elo.parashell.cloud/embed",
    "https://elo.parashell.cloud:8443/embed",
    "https://app.parashell.cloud/account",
]


@pytest.mark.parametrize("target", OFF_ORIGIN_MAIN_FRAME_CASES)
def test_agent_page_blocks_off_origin_main_frame_navigation(
    monkeypatch: pytest.MonkeyPatch, pyside_stubs, target: str
) -> None:
    agent_core = fresh_agent_core(monkeypatch, pyside_stubs)
    page = agent_core._QuietWebEnginePage(
        None, allowed_origin="https://elo.parashell.cloud:443"
    )
    link_clicked = agent_core.QWebEnginePage.NavigationType.NavigationTypeLinkClicked
    allowed = page.acceptNavigationRequest(agent_core.QUrl(target), link_clicked, True)
    assert allowed is False
    assert pyside_stubs == [target]


def test_agent_page_allows_same_origin_and_sub_frame_navigation(
    monkeypatch: pytest.MonkeyPatch, pyside_stubs
) -> None:
    agent_core = fresh_agent_core(monkeypatch, pyside_stubs)
    page = agent_core._QuietWebEnginePage(
        None, allowed_origin="https://elo.parashell.cloud:443"
    )
    typed = agent_core.QWebEnginePage.NavigationType.NavigationTypeTyped
    assert page.acceptNavigationRequest(
        agent_core.QUrl("https://elo.parashell.cloud/embed/new"), typed, True
    )
    assert page.acceptNavigationRequest(
        agent_core.QUrl("https://accounts.google.com/o/oauth2"), typed, False
    )
    assert pyside_stubs == []


def test_agent_page_typed_off_origin_navigation_is_blocked_without_opening_browser(
    monkeypatch: pytest.MonkeyPatch, pyside_stubs
) -> None:
    agent_core = fresh_agent_core(monkeypatch, pyside_stubs)
    page = agent_core._QuietWebEnginePage(
        None, allowed_origin="https://elo.parashell.cloud:443"
    )
    typed = agent_core.QWebEnginePage.NavigationType.NavigationTypeTyped
    assert (
        page.acceptNavigationRequest(
            agent_core.QUrl("https://evil.example.test"), typed, True
        )
        is False
    )
    assert pyside_stubs == []


def test_agent_page_create_window_is_suppressed(
    monkeypatch: pytest.MonkeyPatch, pyside_stubs
) -> None:
    agent_core = fresh_agent_core(monkeypatch, pyside_stubs)
    page = agent_core._QuietWebEnginePage(
        None, allowed_origin="https://elo.parashell.cloud:443"
    )
    assert page.createWindow(object()) is None


PSEUDO_SCHEME_ESCAPE_CASES = [
    "data:text/html,<script>alert(1)</script>",
    "data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==",
    "blob:https://elo.parashell.cloud/1234-5678",
    "blob:null/1234-5678",
    "javascript:alert(1)",
    "file:///etc/passwd",
]


@pytest.mark.parametrize("target", PSEUDO_SCHEME_ESCAPE_CASES)
def test_agent_page_blocks_pseudo_scheme_main_frame_escape(
    monkeypatch: pytest.MonkeyPatch, pyside_stubs, target: str
) -> None:
    agent_core = fresh_agent_core(monkeypatch, pyside_stubs)
    page = agent_core._QuietWebEnginePage(
        None, allowed_origin="https://elo.parashell.cloud:443"
    )
    link_clicked = agent_core.QWebEnginePage.NavigationType.NavigationTypeLinkClicked
    assert (
        page.acceptNavigationRequest(agent_core.QUrl(target), link_clicked, True)
        is False
    )
    assert pyside_stubs == []


@pytest.mark.parametrize("target", ["about:blank", "about:srcdoc"])
def test_agent_page_allows_blank_document_main_frame_navigation(
    monkeypatch: pytest.MonkeyPatch, pyside_stubs, target: str
) -> None:
    agent_core = fresh_agent_core(monkeypatch, pyside_stubs)
    page = agent_core._QuietWebEnginePage(
        None, allowed_origin="https://elo.parashell.cloud:443"
    )
    typed = agent_core.QWebEnginePage.NavigationType.NavigationTypeTyped
    assert page.acceptNavigationRequest(agent_core.QUrl(target), typed, True)
    assert pyside_stubs == []


def test_agent_page_blocks_pseudo_scheme_in_sub_frames_are_untouched(
    monkeypatch: pytest.MonkeyPatch, pyside_stubs
) -> None:
    agent_core = fresh_agent_core(monkeypatch, pyside_stubs)
    page = agent_core._QuietWebEnginePage(
        None, allowed_origin="https://elo.parashell.cloud:443"
    )
    typed = agent_core.QWebEnginePage.NavigationType.NavigationTypeTyped
    assert page.acceptNavigationRequest(
        agent_core.QUrl("data:text/html,<b>ad</b>"), typed, False
    )


def test_agent_ci_workflow_runs_for_agent_changes() -> None:
    workflow = (
        REPO_ROOT / ".github" / "workflows" / "parashell-modules-tests.yml"
    ).read_text(encoding="utf-8")
    assert '"modules/cyt/agent/**"' in workflow
    assert '"modules/src/agent/**"' in workflow
    assert "pull_request:" in workflow
    assert "push:" in workflow
