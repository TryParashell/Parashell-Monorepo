"""Shared pytest fixtures for Parashell module tests."""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
MODULE_SOURCE = REPO_ROOT / "Parashell-Modules" / "Source"
BRIDGE_DIR = MODULE_SOURCE / "Bridge"
AUTH_DIR = MODULE_SOURCE / "Auth"
AGENT_DIR = MODULE_SOURCE / "Agent"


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


@pytest.fixture(autouse=True)
def parashell_test_stubs(monkeypatch: pytest.MonkeyPatch) -> None:
    """Install lightweight stand-ins for FreeCAD/Qt/MCP-only runtime modules."""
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
        PrintMessage=lambda *_: None, PrintError=lambda *_: None
    )
    freecad.Console = console
    monkeypatch.setitem(sys.modules, "FreeCAD", freecad)


def load_module_from_path(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module
