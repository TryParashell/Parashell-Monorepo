from __future__ import annotations

import sys
import types
from typing import Any

import pytest

from parashell_test_support import AGENT_DIR, AUTH_DIR, BRIDGE_DIR


class _DummyTextContent:
    def __init__(self, type: str = "text", text: str = "") -> None:
        self.type = type
        self.text = text


class _DummyImageContent:
    def __init__(self, type: str = "image", data: str = "", mimeType: str = "") -> None:
        self.type = type
        self.data = data
        self.mimeType = mimeType


class _DummyFastMCP:
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.tools: list[Any] = []
        self.resources: list[Any] = []

    def tool(self, *args: Any, **kwargs: Any):
        def decorator(func: Any) -> Any:
            self.tools.append(func)
            return func

        if args and callable(args[0]) and not kwargs:
            return decorator(args[0])
        return decorator

    def resource(self, *args: Any, **kwargs: Any):
        def decorator(func: Any) -> Any:
            self.resources.append(func)
            return func

        return decorator

    def run(self, *args: Any, **kwargs: Any) -> None:
        return None


class _DummyContext:
    pass


class _DummySignal:
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self._slots: list[Any] = []

    def connect(self, slot: Any, *args: Any, **kwargs: Any) -> None:
        self._slots.append(slot)

    def disconnect(self, slot: Any) -> None:
        if slot in self._slots:
            self._slots.remove(slot)

    def emit(self, *args: Any, **kwargs: Any) -> None:
        for slot in list(self._slots):
            slot(*args, **kwargs)


class _DummyQObject:
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        pass


def _slot(*args: Any, **kwargs: Any):
    def decorator(func: Any) -> Any:
        return func

    if args and callable(args[0]) and not isinstance(args[0], type) and not kwargs:
        return args[0]
    return decorator


@pytest.fixture(autouse=True)
def parashell_test_stubs(monkeypatch: pytest.MonkeyPatch) -> None:
    for path in (str(BRIDGE_DIR), str(AUTH_DIR), str(AGENT_DIR)):
        if path not in sys.path:
            sys.path.insert(0, path)

    mcp_mod = types.ModuleType("mcp")
    mcp_server = types.ModuleType("mcp.server")
    mcp_fastmcp = types.ModuleType("mcp.server.fastmcp")
    mcp_fastmcp.FastMCP = _DummyFastMCP
    mcp_fastmcp.Context = _DummyContext
    mcp_types = types.ModuleType("mcp.types")
    mcp_types.TextContent = _DummyTextContent
    mcp_types.ImageContent = _DummyImageContent
    mcp_shared = types.ModuleType("mcp.shared")
    mcp_message = types.ModuleType("mcp.shared.message")
    mcp_message.SessionMessage = object
    monkeypatch.setitem(sys.modules, "mcp", mcp_mod)
    monkeypatch.setitem(sys.modules, "mcp.server", mcp_server)
    monkeypatch.setitem(sys.modules, "mcp.server.fastmcp", mcp_fastmcp)
    monkeypatch.setitem(sys.modules, "mcp.types", mcp_types)
    monkeypatch.setitem(sys.modules, "mcp.shared", mcp_shared)
    monkeypatch.setitem(sys.modules, "mcp.shared.message", mcp_message)

    validators = types.ModuleType("validators")
    validators.url = lambda value: (
        isinstance(value, str) and value.startswith(("http://", "https://"))
    )
    monkeypatch.setitem(sys.modules, "validators", validators)

    calcinator = types.ModuleType("calcinator")
    calcinator.evaluate = lambda expression, variables=None: {
        "success": True,
        "result": expression,
        "variables": variables or {},
    }
    monkeypatch.setitem(sys.modules, "calcinator", calcinator)

    discovery = types.ModuleType("discovery")
    discovery._service_url = lambda value: value.rstrip("/")
    discovery.discover_cortex_url = lambda: "https://cortex.test"
    monkeypatch.setitem(sys.modules, "discovery", discovery)

    freecad = types.ModuleType("FreeCAD")
    console = types.SimpleNamespace(
        PrintMessage=lambda *_: None,
        PrintError=lambda *_: None,
        PrintWarning=lambda *_: None,
    )
    freecad.Console = console
    freecad.getUserAppDataDir = lambda: ""
    freecad.getResourceDir = lambda: ""
    freecad.getHomePath = lambda: ""
    monkeypatch.setitem(sys.modules, "FreeCAD", freecad)

    freecad_gui = types.ModuleType("FreeCADGui")
    freecad_gui.getMainWindow = lambda: None
    monkeypatch.setitem(sys.modules, "FreeCADGui", freecad_gui)

    qt_core = types.ModuleType("PySide6.QtCore")
    qt_core.QObject = _DummyQObject
    qt_core.Signal = _DummySignal
    qt_core.Slot = _slot
    qt_core.QUrl = lambda value: value
    qt_core.Qt = types.SimpleNamespace(
        ConnectionType=types.SimpleNamespace(QueuedConnection=object()),
        DockWidgetArea=types.SimpleNamespace(RightDockWidgetArea=object()),
        Orientation=types.SimpleNamespace(Horizontal=object()),
        AlignmentFlag=types.SimpleNamespace(AlignCenter=object()),
        ToolBarArea=types.SimpleNamespace(TopToolBarArea=object()),
    )
    qt_core.QIODevice = types.SimpleNamespace(
        OpenModeFlag=types.SimpleNamespace(ReadOnly=1, Text=2)
    )
    qt_core.QTimer = types.SimpleNamespace(singleShot=lambda *_: None)
    qt_core.QFile = lambda *_: types.SimpleNamespace(
        open=lambda *_: True,
        readAll=lambda: types.SimpleNamespace(data=lambda: b"// qwebchannel"),
        close=lambda: None,
    )

    qt_gui = types.ModuleType("PySide6.QtGui")
    qt_gui.QDesktopServices = types.SimpleNamespace(openUrl=lambda *_: True)

    qt_widgets = types.ModuleType("PySide6.QtWidgets")
    qt_widgets.QWidget = _DummyQObject
    qt_widgets.QMainWindow = _DummyQObject
    qt_widgets.QDockWidget = type(
        "QDockWidget",
        (_DummyQObject,),
        {"DockWidgetFeature": types.SimpleNamespace(DockWidgetClosable=1, DockWidgetMovable=2)},
    )
    qt_widgets.QToolBar = _DummyQObject
    qt_widgets.QLabel = _DummyQObject
    qt_widgets.QVBoxLayout = _DummyQObject
    qt_widgets.QStackedLayout = _DummyQObject
    qt_widgets.QStyle = types.SimpleNamespace(
        StandardPixmap=types.SimpleNamespace(SP_MessageBoxInformation=object())
    )

    qt_web_channel = types.ModuleType("PySide6.QtWebChannel")
    qt_web_channel.QWebChannel = _DummyQObject
    qt_web_engine_core = types.ModuleType("PySide6.QtWebEngineCore")
    qt_web_engine_core.QWebEnginePage = _DummyQObject
    qt_web_engine_core.QWebEngineProfile = _DummyQObject
    qt_web_engine_core.QWebEngineSettings = types.SimpleNamespace(
        WebAttribute=types.SimpleNamespace(
            JavascriptEnabled=object(),
            LocalStorageEnabled=object(),
            ScrollAnimatorEnabled=object(),
        )
    )
    qt_web_engine_core.QWebEngineScript = type(
        "QWebEngineScript",
        (_DummyQObject,),
        {
            "InjectionPoint": types.SimpleNamespace(DocumentCreation=object()),
            "ScriptWorldId": types.SimpleNamespace(MainWorld=object()),
        },
    )
    qt_web_engine_widgets = types.ModuleType("PySide6.QtWebEngineWidgets")
    qt_web_engine_widgets.QWebEngineView = _DummyQObject

    pyside = types.ModuleType("PySide6")
    pyside.QtCore = qt_core
    pyside.QtGui = qt_gui
    pyside.QtWidgets = qt_widgets
    monkeypatch.setitem(sys.modules, "PySide6", pyside)
    monkeypatch.setitem(sys.modules, "PySide6.QtCore", qt_core)
    monkeypatch.setitem(sys.modules, "PySide6.QtGui", qt_gui)
    monkeypatch.setitem(sys.modules, "PySide6.QtWidgets", qt_widgets)
    monkeypatch.setitem(sys.modules, "PySide6.QtWebChannel", qt_web_channel)
    monkeypatch.setitem(sys.modules, "PySide6.QtWebEngineCore", qt_web_engine_core)
    monkeypatch.setitem(sys.modules, "PySide6.QtWebEngineWidgets", qt_web_engine_widgets)
