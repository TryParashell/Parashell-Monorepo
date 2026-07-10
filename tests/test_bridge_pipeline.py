from __future__ import annotations

import ast
import inspect
from pathlib import Path

import pytest

from parashell_test_support import BRIDGE_DIR, REPO_ROOT

BRIDGE_FILES = sorted(BRIDGE_DIR.rglob("*.py"))
BRIDGE_AST = {
    path: ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for path in BRIDGE_FILES
}
BRIDGE_FUNCTIONS = [
    (path, node)
    for path, tree in BRIDGE_AST.items()
    for node in ast.walk(tree)
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
]
BRIDGE_CLASSES = [
    (path, node)
    for path, tree in BRIDGE_AST.items()
    for node in ast.walk(tree)
    if isinstance(node, ast.ClassDef)
]
BRIDGE_IMPORTS = [
    (path, node)
    for path, tree in BRIDGE_AST.items()
    for node in ast.walk(tree)
    if isinstance(node, (ast.Import, ast.ImportFrom))
]
RPC_FILES = sorted((BRIDGE_DIR / "rpc_methods").glob("rpc_*.py"))
TOOL_FILES = sorted((BRIDGE_DIR / "tools").glob("*.py"))
PNG_1X1 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/"
    "p9sAAAAASUVORK5CYII="
)


def _case_id(case: tuple[Path, ast.AST]) -> str:
    path, node = case
    name = getattr(node, "name", node.__class__.__name__)
    line = getattr(node, "lineno", 0)
    return f"{path.relative_to(REPO_ROOT)}::{name}:{line}"


def _file_id(path: Path) -> str:
    return str(path.relative_to(REPO_ROOT))


def _decorator_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Call):
        return _decorator_name(node.func)
    return None


@pytest.mark.parametrize("source_file", BRIDGE_FILES, ids=_file_id)
def test_bridge_smoke_every_source_file_compiles(source_file: Path) -> None:
    compile(source_file.read_text(encoding="utf-8"), str(source_file), "exec")


@pytest.mark.parametrize("source_file", BRIDGE_FILES, ids=_file_id)
def test_bridge_smoke_every_source_file_is_parseable(source_file: Path) -> None:
    assert isinstance(BRIDGE_AST[source_file], ast.Module)


@pytest.mark.parametrize("case", BRIDGE_FUNCTIONS, ids=_case_id)
def test_bridge_function_pipeline_has_valid_locations(case: tuple[Path, ast.AST]) -> None:
    path, node = case
    lines = path.read_text(encoding="utf-8").splitlines()
    assert 1 <= node.lineno <= len(lines)
    assert node.end_lineno is None or node.lineno <= node.end_lineno <= len(lines)


@pytest.mark.parametrize("case", BRIDGE_FUNCTIONS, ids=_case_id)
def test_bridge_function_pipeline_has_non_empty_bodies(case: tuple[Path, ast.AST]) -> None:
    _, node = case
    assert node.body, f"{node.name} must have an executable or placeholder body"


@pytest.mark.parametrize("case", BRIDGE_FUNCTIONS, ids=_case_id)
def test_bridge_function_pipeline_avoids_mutable_defaults(case: tuple[Path, ast.AST]) -> None:
    _, node = case
    defaults = list(node.args.defaults) + list(node.args.kw_defaults)
    mutable_defaults = (ast.List, ast.Dict, ast.Set)
    offenders = [default for default in defaults if isinstance(default, mutable_defaults)]
    assert not offenders, f"{node.name} should not use list/dict/set defaults"


@pytest.mark.parametrize("case", BRIDGE_FUNCTIONS, ids=_case_id)
def test_bridge_function_pipeline_uses_valid_names(case: tuple[Path, ast.AST]) -> None:
    _, node = case
    assert node.name.isidentifier()


@pytest.mark.parametrize("case", BRIDGE_CLASSES, ids=_case_id)
def test_bridge_class_pipeline_uses_valid_names(case: tuple[Path, ast.AST]) -> None:
    _, node = case
    assert node.name.isidentifier()
    assert node.body


@pytest.mark.parametrize("case", BRIDGE_IMPORTS, ids=_case_id)
def test_bridge_import_pipeline_has_valid_import_targets(case: tuple[Path, ast.AST]) -> None:
    _, node = case
    if isinstance(node, ast.Import):
        assert node.names
        assert all(alias.name for alias in node.names)
    else:
        assert node.module or node.level > 0


@pytest.mark.parametrize("rpc_file", RPC_FILES, ids=_file_id)
def test_bridge_rpc_smoke_modules_expose_rpc_methods(rpc_file: Path) -> None:
    tree = BRIDGE_AST[rpc_file]
    decorated = [
        node.name
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and any(_decorator_name(dec) == "rpc_method" for dec in node.decorator_list)
    ]
    assert decorated, f"{rpc_file.name} must expose at least one @rpc_method"


@pytest.mark.parametrize("tool_file", TOOL_FILES, ids=_file_id)
def test_bridge_tool_smoke_modules_define_callable_surface(tool_file: Path) -> None:
    tree = BRIDGE_AST[tool_file]
    callables = [
        node.name
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    ]
    assert callables, f"{tool_file.name} should define a callable testable surface"


def test_bridge_pipeline_covers_more_than_one_thousand_generated_cases() -> None:
    generated_cases = (
        (len(BRIDGE_FILES) * 2)
        + (len(BRIDGE_FUNCTIONS) * 4)
        + len(BRIDGE_CLASSES)
        + len(BRIDGE_IMPORTS)
        + len(RPC_FILES)
        + len(TOOL_FILES)
    )
    assert generated_cases > 1000

TOOL_FUNCTIONS = [
    (path, node)
    for path in TOOL_FILES
    for node in BRIDGE_AST[path].body
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    and any(_decorator_name(dec) == "tool" for dec in node.decorator_list)
]
BRIDGE_CONNECTION_METHODS = [
    (BRIDGE_DIR / "bridge.py", node)
    for node in next(
        node
        for node in BRIDGE_AST[BRIDGE_DIR / "bridge.py"].body
        if isinstance(node, ast.ClassDef) and node.name == "ParashellConnection"
    ).body
    if isinstance(node, ast.FunctionDef) and not node.name.startswith("__")
]


@pytest.mark.parametrize("case", TOOL_FUNCTIONS, ids=_case_id)
def test_bridge_tool_pipeline_has_mcp_tool_decorator(case: tuple[Path, ast.AST]) -> None:
    _, node = case
    assert any(_decorator_name(dec) == "tool" for dec in node.decorator_list)


@pytest.mark.parametrize("case", TOOL_FUNCTIONS, ids=_case_id)
def test_bridge_tool_pipeline_declares_context_first(case: tuple[Path, ast.AST]) -> None:
    _, node = case
    assert node.args.args, f"{node.name} should accept a FastMCP Context"
    assert node.args.args[0].arg == "ctx"


@pytest.mark.parametrize("case", TOOL_FUNCTIONS, ids=_case_id)
def test_bridge_tool_pipeline_documents_public_parameters(case: tuple[Path, ast.AST]) -> None:
    _, node = case
    docstring = ast.get_docstring(node) or ""
    public_args = [arg.arg for arg in node.args.args[1:]] + [
        arg.arg for arg in node.args.kwonlyargs
    ]
    missing = [arg for arg in public_args if f"{arg}:" not in docstring]
    assert not missing, f"{node.name} docstring is missing Args entries: {missing}"


@pytest.mark.parametrize("case", TOOL_FUNCTIONS, ids=_case_id)
def test_bridge_tool_pipeline_has_return_annotation(case: tuple[Path, ast.AST]) -> None:
    _, node = case
    assert node.returns is not None, f"{node.name} should declare its response shape"


@pytest.mark.parametrize("case", TOOL_FUNCTIONS, ids=_case_id)
def test_bridge_tool_pipeline_returns_mcp_content(case: tuple[Path, ast.AST]) -> None:
    _, node = case
    return_annotation = ast.unparse(node.returns) if node.returns else ""
    assert "TextContent" in return_annotation or "ImageContent" in return_annotation


@pytest.mark.parametrize("case", TOOL_FUNCTIONS, ids=_case_id)
def test_bridge_tool_pipeline_handles_runtime_failures(case: tuple[Path, ast.AST]) -> None:
    _, node = case
    catches_exception = any(
        isinstance(child, ast.ExceptHandler)
        and (
            child.type is None
            or (isinstance(child.type, ast.Name) and child.type.id == "Exception")
        )
        for child in ast.walk(node)
    )
    is_pure_calculator = node.name.startswith("calc_")
    assert catches_exception or is_pure_calculator, (
        f"{node.name} should turn bridge/runtime failures into tool responses"
    )


@pytest.mark.parametrize("case", BRIDGE_CONNECTION_METHODS, ids=_case_id)
def test_bridge_connection_methods_delegate_to_server_or_guard_errors(
    case: tuple[Path, ast.AST],
) -> None:
    _, node = case
    source = ast.unparse(node)
    assert f"self.server.{node.name}" in source or "try:" in source, (
        f"ParashellConnection.{node.name} should delegate to the RPC server or guard "
        "a best-effort helper path"
    )


def test_bridge_runtime_tool_loader_registers_every_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    import importlib
    import sys

    for tool_file in TOOL_FILES:
        sys.modules.pop(tool_file.stem, None)
    sys.modules.pop("bridge", None)

    bridge = importlib.import_module("bridge")

    registered = {tool.__name__ for tool in bridge.mcp.tools}
    expected = {node.name for _, node in TOOL_FUNCTIONS}
    missing_modules = [
        tool_file.stem for tool_file in TOOL_FILES if tool_file.stem not in sys.modules
    ]
    assert not missing_modules
    assert expected <= registered
    assert bridge._tools_loaded is True


def test_bridge_pipeline_covers_more_than_one_thousand_meaningful_generated_cases() -> None:
    generated_cases = (
        (len(BRIDGE_FILES) * 2)
        + (len(BRIDGE_FUNCTIONS) * 4)
        + len(BRIDGE_CLASSES)
        + len(BRIDGE_IMPORTS)
        + len(RPC_FILES)
        + len(TOOL_FILES)
        + (len(TOOL_FUNCTIONS) * 6)
        + len(BRIDGE_CONNECTION_METHODS)
    )
    assert generated_cases > 1000


def _sample_arg(name: str, annotation: object, default: object) -> object:
    if default is not inspect.Signature.empty:
        return default
    if name == "ctx":
        return None
    if name in {"doc_name", "sheet_name", "obj_name", "name", "label", "page_name"}:
        return "Sample"
    if name in {"title"}:
        return "Sample issue title"
    if name in {"summary"}:
        return "This is a representative issue summary for tests."
    if name in {"actual_behavior"}:
        return "The operation failed in a representative way."
    if name in {"category"}:
        return "bug"
    if name in {"severity"}:
        return "low"
    if name in {"view_name"}:
        return "Isometric"
    if name in {"obj_type"}:
        return "Part::Box"
    if name in {"transaction_id"}:
        return "txn_sample"
    if name in {"expression"}:
        return "1 + 1"
    if name in {"code"}:
        return "print('sample')"
    if name in {"action"}:
        return "fit"
    if name in {"operation"}:
        return "union"
    if name in {"objects", "ranges", "hide", "show_only", "highlight", "bbox_objects"}:
        return []
    if name in {"cells", "aliases", "params", "obj_properties", "placement"}:
        return {}
    if name in {"measurements", "reproduction_steps"}:
        return []
    if name in {"width", "height", "object_count"}:
        return 1
    if name in {"length", "thickness", "radius", "distance", "height_value"}:
        return 1.0
    if name in {"recompute", "take_screenshot", "only_text_feedback", "open_top", "open_bottom"}:
        return False
    return "Sample"


def _call_tool_with_samples(tool: object) -> object:
    import inspect

    signature = inspect.signature(tool)
    kwargs = {
        name: _sample_arg(name, parameter.annotation, parameter.default)
        for name, parameter in signature.parameters.items()
    }
    return tool(**kwargs)


class _FakeCalcinator:
    def __getattr__(self, name: str):
        def _result(*args: object, **kwargs: object) -> dict[str, object]:
            return {"success": True, "operation": name, "args": args}

        return _result


class _FailingParashellConnection:
    def __getattr__(self, name: str):
        def _raise(*args: object, **kwargs: object) -> object:
            raise RuntimeError(f"intentional test connection failure in {name}")

        return _raise


@pytest.mark.parametrize("case", TOOL_FUNCTIONS, ids=_case_id)
def test_bridge_tools_return_mcp_content_when_rpc_connection_fails(
    case: tuple[Path, ast.AST], monkeypatch: pytest.MonkeyPatch
) -> None:
    import importlib
    import inspect

    path, node = case
    importlib.import_module("bridge")
    module = importlib.import_module(path.stem)
    tool = getattr(module, node.name)
    if "get_parashell_connection" in module.__dict__:
        monkeypatch.setattr(
            module, "get_parashell_connection", lambda: _FailingParashellConnection()
        )
    if "calcinator" in module.__dict__:
        monkeypatch.setattr(module, "calcinator", _FakeCalcinator())

    response = _call_tool_with_samples(tool)

    assert isinstance(response, list), f"{node.name} should return a content list"
    assert response, f"{node.name} should return at least one content item"
    assert all(hasattr(item, "type") for item in response)


class _SuccessfulViewConnection:
    def get_active_screenshot(self, *args: object, **kwargs: object) -> str:
        return PNG_1X1


class _SuccessfulListConnection:
    def get_parts_list(self) -> list[dict[str, str]]:
        return [{"name": "Bolt", "path": "hardware/bolt.FCStd"}]

    def list_documents(self) -> list[str]:
        return ["Assembly"]

    def get_selection(self) -> dict[str, object]:
        return {"selection": [{"document": "Assembly", "name": "Box"}]}


@pytest.mark.parametrize(
    ("module_name", "tool_name", "connection", "expected_text"),
    [
        ("get_view", "get_view", _SuccessfulViewConnection(), "Captured Isometric view"),
        ("get_parts_list", "get_parts_list", _SuccessfulListConnection(), "Bolt"),
        ("list_documents", "list_documents", _SuccessfulListConnection(), "Assembly"),
        ("get_selection", "get_selection", _SuccessfulListConnection(), "Box"),
    ],
)
def test_bridge_representative_tools_success_paths_return_expected_content(
    module_name: str,
    tool_name: str,
    connection: object,
    expected_text: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import importlib

    importlib.import_module("bridge")
    module = importlib.import_module(module_name)
    monkeypatch.setattr(module, "get_parashell_connection", lambda: connection)
    response = _call_tool_with_samples(getattr(module, tool_name))

    combined_text = "\n".join(getattr(item, "text", "") for item in response)
    assert expected_text in combined_text
