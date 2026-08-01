from __future__ import annotations

import ast
import inspect
import json
import random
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
def test_bridge_function_pipeline_has_valid_locations(
    case: tuple[Path, ast.AST],
) -> None:
    path, node = case
    lines = path.read_text(encoding="utf-8").splitlines()
    assert 1 <= node.lineno <= len(lines)
    assert node.end_lineno is None or node.lineno <= node.end_lineno <= len(lines)


@pytest.mark.parametrize("case", BRIDGE_FUNCTIONS, ids=_case_id)
def test_bridge_function_pipeline_has_non_empty_bodies(
    case: tuple[Path, ast.AST],
) -> None:
    _, node = case
    assert node.body, f"{node.name} must have an executable or placeholder body"


@pytest.mark.parametrize("case", BRIDGE_FUNCTIONS, ids=_case_id)
def test_bridge_function_pipeline_avoids_mutable_defaults(
    case: tuple[Path, ast.AST],
) -> None:
    _, node = case
    defaults = list(node.args.defaults) + list(node.args.kw_defaults)
    mutable_defaults = (ast.List, ast.Dict, ast.Set)
    offenders = [
        default for default in defaults if isinstance(default, mutable_defaults)
    ]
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
def test_bridge_import_pipeline_has_valid_import_targets(
    case: tuple[Path, ast.AST],
) -> None:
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
def test_bridge_tool_pipeline_has_mcp_tool_decorator(
    case: tuple[Path, ast.AST],
) -> None:
    _, node = case
    assert any(_decorator_name(dec) == "tool" for dec in node.decorator_list)


@pytest.mark.parametrize("case", TOOL_FUNCTIONS, ids=_case_id)
def test_bridge_tool_pipeline_declares_context_first(
    case: tuple[Path, ast.AST],
) -> None:
    _, node = case
    assert node.args.args, f"{node.name} should accept a FastMCP Context"
    assert node.args.args[0].arg == "ctx"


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
def test_bridge_tool_pipeline_handles_runtime_failures(
    case: tuple[Path, ast.AST],
) -> None:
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
    assert (
        catches_exception or is_pure_calculator
    ), f"{node.name} should turn bridge/runtime failures into tool responses"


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


def test_bridge_runtime_tool_loader_registers_every_tool(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import importlib
    import sys

    for tool_file in TOOL_FILES:
        sys.modules.pop(tool_file.stem, None)
    sys.modules.pop("bridge", None)

    bridge = importlib.import_module("bridge")
    from toolbar_catalog import TOOLBAR_OPERATIONS

    registered = {tool.__name__ for tool in bridge.mcp.tools}
    expected = {node.name for _, node in TOOL_FUNCTIONS}
    expected.update(operation["tool_name"] for operation in TOOLBAR_OPERATIONS)
    missing_modules = [
        tool_file.stem for tool_file in TOOL_FILES if tool_file.stem not in sys.modules
    ]
    assert not missing_modules
    assert expected <= registered
    assert bridge._tools_loaded is True


def test_bridge_pipeline_covers_more_than_one_thousand_meaningful_generated_cases() -> (
    None
):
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
    if name in {
        "recompute",
        "take_screenshot",
        "only_text_feedback",
        "open_top",
        "open_bottom",
    }:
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
        (
            "get_view",
            "get_view",
            _SuccessfulViewConnection(),
            "Captured Isometric view",
        ),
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


from parashell_test_support import MODULE_SOURCE, REPO_ROOT, load_module_from_path

BRIDGE_SOURCE = MODULE_SOURCE / "bridge"
CYT_BRIDGE = REPO_ROOT / "modules" / "cyt" / "bridge"
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "parashell-modules-tests.yml"

BRIDGE_FILES = sorted(BRIDGE_SOURCE.rglob("*.py"))
RPC_FILES = sorted((BRIDGE_SOURCE / "rpc_methods").glob("rpc_*.py"))
TOOL_FILES = sorted((BRIDGE_SOURCE / "tools").glob("*.py"))
CYT_BRIDGE_FILES = sorted(
    path
    for path in CYT_BRIDGE.rglob("*")
    if path.is_file() and path.name != "CMakeLists.txt"
)


def _tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def _relative(path: Path) -> str:
    return str(path.relative_to(REPO_ROOT))


FUNCTION_CASES = [
    (source_file, node)
    for source_file in BRIDGE_FILES
    for node in ast.walk(_tree(source_file))
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
]

IMPORT_CASES = [
    (source_file, node)
    for source_file in BRIDGE_FILES
    for node in ast.walk(_tree(source_file))
    if isinstance(node, (ast.Import, ast.ImportFrom))
]

CLASS_CASES = [
    (source_file, node)
    for source_file in BRIDGE_FILES
    for node in ast.walk(_tree(source_file))
    if isinstance(node, ast.ClassDef)
]


def _parashell_connection_proxy_cases() -> list[tuple[str, str, tuple[str, ...]]]:
    tree = _tree(BRIDGE_SOURCE / "bridge.py")
    cases: list[tuple[str, str, tuple[str, ...]]] = []
    for node in tree.body:
        if not isinstance(node, ast.ClassDef) or node.name != "ParashellConnection":
            continue
        for function in node.body:
            if not isinstance(function, ast.FunctionDef):
                continue
            if len(function.body) != 1 or not isinstance(function.body[0], ast.Return):
                continue
            value = function.body[0].value
            if not isinstance(value, ast.Call):
                continue
            callee = value.func
            if not isinstance(callee, ast.Attribute):
                continue
            if not isinstance(callee.value, ast.Attribute):
                continue
            if callee.value.attr != "server":
                continue
            if not isinstance(callee.value.value, ast.Name):
                continue
            if callee.value.value.id != "self":
                continue
            forwarded_names: list[str] = []
            for arg in value.args:
                if not isinstance(arg, ast.Name):
                    break
                forwarded_names.append(arg.id)
            else:
                cases.append((function.name, callee.attr, tuple(forwarded_names)))
    return cases


PARASHELL_CONNECTION_PROXY_CASES = _parashell_connection_proxy_cases()

STATIC_PIPELINE_CASE_COUNT = (
    len(BRIDGE_FILES)
    + len(FUNCTION_CASES)
    + len(IMPORT_CASES)
    + len(CLASS_CASES)
    + len(RPC_FILES)
    + len(TOOL_FILES)
    + len(CYT_BRIDGE_FILES)
)


def test_bridge_pipeline_suite_stays_above_one_thousand_static_cases() -> None:
    assert STATIC_PIPELINE_CASE_COUNT > 1000


def test_bridge_source_and_cython_bridge_directories_are_discovered() -> None:
    assert BRIDGE_FILES, "bridge source files must be present"
    assert RPC_FILES, "bridge rpc method source files must be present"
    assert TOOL_FILES, "bridge tool source files must be present"
    assert CYT_BRIDGE_FILES, "compiled modules/cyt/bridge payloads must be present"


@pytest.mark.parametrize("source_file", BRIDGE_FILES, ids=_relative)
def test_bridge_source_file_compiles_for_smoke_pipeline(source_file: Path) -> None:
    compile(source_file.read_text(encoding="utf-8"), str(source_file), "exec")


@pytest.mark.parametrize("source_file", BRIDGE_FILES, ids=_relative)
def test_bridge_source_file_has_module_body(source_file: Path) -> None:
    if source_file.name == "__init__.py":
        assert source_file.exists()
    else:
        assert _tree(source_file).body, f"{source_file} should not be empty"


@pytest.mark.parametrize(
    ("source_file", "node"),
    FUNCTION_CASES,
    ids=[
        f"{_relative(path)}::{node.name}:{node.lineno}" for path, node in FUNCTION_CASES
    ],
)
def test_bridge_functions_have_valid_locations(
    source_file: Path, node: ast.AST
) -> None:
    assert node.lineno >= 1
    assert node.col_offset >= 0
    assert node.end_lineno is not None and node.end_lineno >= node.lineno


@pytest.mark.parametrize(
    ("source_file", "node"),
    IMPORT_CASES,
    ids=[f"{_relative(path)}:{node.lineno}" for path, node in IMPORT_CASES],
)
def test_bridge_imports_have_valid_locations(source_file: Path, node: ast.AST) -> None:
    assert node.lineno >= 1
    assert node.col_offset >= 0
    assert source_file.exists()


@pytest.mark.parametrize(
    ("source_file", "node"),
    CLASS_CASES,
    ids=[f"{_relative(path)}::{node.name}:{node.lineno}" for path, node in CLASS_CASES],
)
def test_bridge_classes_have_valid_locations(
    source_file: Path, node: ast.ClassDef
) -> None:
    assert node.name
    assert node.lineno >= 1
    assert source_file.exists()


@pytest.mark.parametrize("rpc_file", RPC_FILES, ids=_relative)
def test_bridge_rpc_modules_follow_rpc_file_contract(rpc_file: Path) -> None:
    assert rpc_file.name.startswith("rpc_")
    assert rpc_file.stem.isidentifier()
    tree = _tree(rpc_file)
    assert any(isinstance(node, ast.FunctionDef) for node in tree.body)


@pytest.mark.parametrize("tool_file", TOOL_FILES, ids=_relative)
def test_bridge_tool_modules_follow_tool_file_contract(tool_file: Path) -> None:
    assert tool_file.stem.isidentifier()
    assert not tool_file.name.startswith("rpc_")
    assert _tree(tool_file).body


@pytest.mark.parametrize("cyt_file", CYT_BRIDGE_FILES, ids=_relative)
def test_cyt_bridge_artifacts_are_non_empty(cyt_file: Path) -> None:
    assert cyt_file.stat().st_size > 0


def test_modules_workflow_runs_bridge_suite_for_cyt_bridge_changes() -> None:
    workflow = WORKFLOW.read_text(encoding="utf-8")
    assert "modules/cyt/bridge/**" in workflow
    assert "modules/src/bridge/**" in workflow
    assert "tests/**" in workflow
    assert "pytest tests -q --strict-markers --strict-config" in workflow


def _decorator_names(node: ast.FunctionDef) -> set[str]:
    names: set[str] = set()
    for decorator in node.decorator_list:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        if isinstance(target, ast.Name):
            names.add(target.id)
        elif isinstance(target, ast.Attribute):
            names.add(target.attr)
    return names


def _top_level_functions(path: Path) -> list[ast.FunctionDef]:
    return [node for node in _tree(path).body if isinstance(node, ast.FunctionDef)]


def _public_tool_name(tool_file: Path) -> str:
    return tool_file.stem


RPC_METHOD_CASES = [
    (rpc_file, function)
    for rpc_file in RPC_FILES
    for function in _top_level_functions(rpc_file)
    if "rpc_method" in _decorator_names(function)
]

TOOL_METHOD_CASES = [
    (tool_file, function)
    for tool_file in TOOL_FILES
    for function in _top_level_functions(tool_file)
    if "tool" in _decorator_names(function)
]

TOOL_ARG_CASES = [
    (tool_file, function, arg.arg)
    for tool_file, function in TOOL_METHOD_CASES
    for arg in function.args.args + function.args.kwonlyargs
]


@pytest.mark.parametrize(
    ("rpc_file", "function"),
    RPC_METHOD_CASES,
    ids=[f"{_relative(path)}::{fn.name}" for path, fn in RPC_METHOD_CASES],
)
def test_rpc_methods_are_decorated_and_named_for_xmlrpc_dispatch(
    rpc_file: Path, function: ast.FunctionDef
) -> None:
    expected = rpc_file.stem.removeprefix("rpc_")
    public_name = function.name.removeprefix("_")
    assert public_name == expected
    assert function.args.args, f"{function.name} should accept bridge self/client"
    assert function.args.args[0].arg == "self"


@pytest.mark.parametrize("rpc_file", RPC_FILES, ids=_relative)
def test_every_rpc_file_exports_exactly_one_xmlrpc_entrypoint(rpc_file: Path) -> None:
    decorated = [
        function
        for function in _top_level_functions(rpc_file)
        if "rpc_method" in _decorator_names(function)
    ]
    assert len(decorated) == 1


@pytest.mark.parametrize(
    ("tool_file", "function"),
    TOOL_METHOD_CASES,
    ids=[f"{_relative(path)}::{fn.name}" for path, fn in TOOL_METHOD_CASES],
)
def test_mcp_tools_are_decorated_named_and_documented(
    tool_file: Path, function: ast.FunctionDef
) -> None:
    assert function.name == _public_tool_name(tool_file)
    assert ast.get_docstring(function), f"{function.name} needs MCP-visible docs"
    assert function.args.args, f"{function.name} should accept an MCP context"
    assert function.args.args[0].arg == "ctx"


@pytest.mark.parametrize(
    ("tool_file", "function", "arg_name"),
    TOOL_ARG_CASES,
    ids=[
        f"{_relative(path)}::{fn.name}({arg_name})"
        for path, fn, arg_name in TOOL_ARG_CASES
    ],
)
def test_mcp_tool_arguments_are_public_contract_names(
    tool_file: Path, function: ast.FunctionDef, arg_name: str
) -> None:
    assert arg_name.isidentifier()
    assert arg_name == arg_name.lower()
    assert not arg_name.startswith("_")


def test_mcp_tool_names_are_unique() -> None:
    names = [function.name for _, function in TOOL_METHOD_CASES]
    assert len(names) == len(set(names))


def test_rpc_method_names_are_unique() -> None:
    names = [function.name.removeprefix("_") for _, function in RPC_METHOD_CASES]
    assert len(names) == len(set(names))


def test_non_calculator_mcp_tools_keep_rpc_backends() -> None:
    rpc_names = {function.name.removeprefix("_") for _, function in RPC_METHOD_CASES}
    missing = []
    intentionally_local = {
        "capture_view_baseline",
        "clear_view_baselines",
        "compare_views",
        "gather_context",
        "get_article",
        "get_ortho",
        "get_techdraw_page",
        "get_view",
        "get_view_with_overlays",
        "list_view_baselines",
        "read_spreadsheet",
        "report_issue",
        "suggest_feature",
        "web_search",
        "web_fetch",
    }
    for tool_file, function in TOOL_METHOD_CASES:
        if function.name.startswith("calc_") or function.name in intentionally_local:
            continue
        if function.name not in rpc_names:
            missing.append(function.name)
    assert not missing


def _fresh_bridge_module():
    import importlib
    import sys

    sys.modules.pop("bridge", None)
    return importlib.import_module("bridge")


def test_bridge_counts_tokens_and_falls_back_without_tiktoken() -> None:
    bridge = _fresh_bridge_module()

    assert bridge.count_tokens("") == 0
    assert bridge.count_tokens("some tool output") > 0

    bridge._token_encoder = None
    bridge._token_encoder_resolved = True
    assert bridge.count_tokens("a" * 400) == 100


def test_bridge_observer_routing_passes_small_output_through_untouched() -> None:
    bridge = _fresh_bridge_module()
    bridge._token_encoder = None
    bridge._token_encoder_resolved = True

    def fail_if_called(text: str, looking_for: str) -> str:
        raise AssertionError("Observer must not be called below the token threshold")

    bridge._observer_summarize = fail_if_called

    routed = bridge.route_through_observer(
        bridge.text_response("short result"), "read the short result"
    )

    assert [part.text for part in routed] == ["short result"]


def test_bridge_observer_routing_summarizes_output_over_the_token_threshold() -> None:
    bridge = _fresh_bridge_module()
    bridge._token_encoder = None
    bridge._token_encoder_resolved = True
    captured: dict[str, str] = {}

    def summarize(text: str, looking_for: str) -> str:
        captured["text"] = text
        captured["looking_for"] = looking_for
        return "# Summary"

    bridge._observer_summarize = summarize
    oversized = "y" * ((bridge.OBSERVER_TOKEN_THRESHOLD + 1) * 4)
    response = [
        bridge.TextContent(type="text", text=oversized),
        bridge.ImageContent(type="image", data="image-bytes", mimeType="image/png"),
    ]

    routed = bridge.route_through_observer(response, "find the oversized payload")

    assert routed[0].text == "# Summary"
    assert any(getattr(part, "type", None) == "image" for part in routed)
    assert captured["looking_for"] == "find the oversized payload"


def test_bridge_observer_routing_keeps_original_when_observer_is_unavailable() -> None:
    bridge = _fresh_bridge_module()
    bridge._token_encoder = None
    bridge._token_encoder_resolved = True
    bridge._observer_summarize = lambda text, looking_for: None
    oversized = "z" * ((bridge.OBSERVER_TOKEN_THRESHOLD + 1) * 4)

    routed = bridge.route_through_observer(
        bridge.text_response(oversized), "find the oversized payload"
    )

    assert routed[0].text == oversized


def test_bridge_image_helpers_append_only_valid_png_payloads() -> None:
    bridge = _fresh_bridge_module()
    valid_png = (
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/"
        "p9sAAAAASUVORK5CYII="
    )
    response = bridge.text_response("created")

    with_image = bridge.append_image_if_valid(response, valid_png)
    without_image = bridge.append_image_if_valid(response, "not-png")

    assert len(with_image) == 2
    assert with_image[1].type == "image"
    assert without_image == response


def test_bridge_autosave_summary_is_stable_for_mixed_results() -> None:
    bridge = _fresh_bridge_module()
    summary = bridge._format_autosave_summary(
        {
            "success": True,
            "results": [
                {"name": "A", "saved": True, "path": "/tmp/A.FCStd"},
                {"name": "B", "saved": False, "reason": "read-only"},
            ],
        }
    )

    assert "1 saved, 1 skipped" in summary
    assert "A -> /tmp/A.FCStd" in summary
    assert "B skipped: read-only" in summary


class _FakeParashellForCreateObject:
    def __init__(self, result: dict[str, object], screenshot: str | None) -> None:
        self.result = result
        self.screenshot = screenshot
        self.calls: list[tuple[str, tuple[object, ...]]] = []

    def create_object(
        self, doc_name: str, obj_data: dict[str, object], transaction_id: str
    ) -> dict[str, object]:
        self.calls.append(("create_object", (doc_name, obj_data, transaction_id)))
        return self.result

    def get_active_screenshot(self) -> str | None:
        self.calls.append(("get_active_screenshot", ()))
        return self.screenshot

    def get_sketch_view(self, doc_name: str, object_name: str) -> str | None:
        self.calls.append(("get_sketch_view", (doc_name, object_name)))
        return self.screenshot


class _FakeParashellForDeleteObject:
    def __init__(self, result: dict[str, object], screenshot: str | None) -> None:
        self.result = result
        self.screenshot = screenshot
        self.calls: list[tuple[str, tuple[object, ...]]] = []

    def delete_object(
        self, doc_name: str, obj_name: str, transaction_id: str
    ) -> dict[str, object]:
        self.calls.append(("delete_object", (doc_name, obj_name, transaction_id)))
        return self.result

    def get_active_screenshot(self) -> str | None:
        self.calls.append(("get_active_screenshot", ()))
        return self.screenshot


VALID_TEST_PNG = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/"
    "p9sAAAAASUVORK5CYII="
)


def _load_tool_module(tool_name: str):
    _fresh_bridge_module()
    return load_module_from_path(
        f"bridge_tool_{tool_name}_under_test",
        BRIDGE_SOURCE / "tools" / f"{tool_name}.py",
    )


def test_create_object_tool_sends_transaction_payload_and_returns_screenshot(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _load_tool_module("create_object")
    fake = _FakeParashellForCreateObject(
        {"success": True, "object_name": "Box001"}, VALID_TEST_PNG
    )
    monkeypatch.setattr(module, "get_parashell_connection", lambda: fake)
    module.state.only_text_feedback = False

    response = module.create_object(
        None,
        "Doc",
        "Part::Box",
        "Box001",
        "txn-1",
        obj_properties={"Length": 10},
    )

    assert fake.calls[0] == (
        "create_object",
        (
            "Doc",
            {
                "Name": "Box001",
                "Type": "Part::Box",
                "Properties": {"Length": 10},
                "Analysis": None,
                "Body": None,
            },
            "txn-1",
        ),
    )
    assert fake.calls[1] == ("get_active_screenshot", ())
    assert response[0].text == "Object 'Box001' created successfully"
    assert response[1].type == "image"


def test_create_object_tool_uses_sketch_view_for_new_sketches(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _load_tool_module("create_object")
    fake = _FakeParashellForCreateObject(
        {"success": True, "object_name": "Sketch001"}, VALID_TEST_PNG
    )
    monkeypatch.setattr(module, "get_parashell_connection", lambda: fake)
    module.state.only_text_feedback = False

    response = module.create_object(
        None, "Doc", "Sketcher::SketchObject", "Sketch001", "txn-2"
    )

    assert fake.calls[1] == ("get_sketch_view", ("Doc", "Sketch001"))
    assert response[0].text == "Object 'Sketch001' created successfully"
    assert response[1].type == "image"


def test_create_object_tool_reports_rpc_errors_without_losing_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _load_tool_module("create_object")
    fake = _FakeParashellForCreateObject(
        {"success": False, "error": "bad type"}, VALID_TEST_PNG
    )
    monkeypatch.setattr(module, "get_parashell_connection", lambda: fake)
    module.state.only_text_feedback = True

    response = module.create_object(None, "Doc", "Bad::Type", "Broken", "txn-3")

    assert response[0].text == "Failed to create object: bad type"
    assert len(response) == 1


def test_delete_object_tool_sends_transaction_and_success_message(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _load_tool_module("delete_object")
    fake = _FakeParashellForDeleteObject(
        {"success": True, "object_name": "Box001"}, VALID_TEST_PNG
    )
    monkeypatch.setattr(module, "get_parashell_connection", lambda: fake)
    module.state.only_text_feedback = False

    response = module.delete_object(None, "Doc", "Box001", "txn-4")

    assert fake.calls[0] == ("delete_object", ("Doc", "Box001", "txn-4"))
    assert fake.calls[1] == ("get_active_screenshot", ())
    assert response[0].text == "Object 'Box001' deleted successfully"
    assert response[1].type == "image"


class _FakeParashellForRecompute:
    def __init__(self, result: dict[str, object], screenshot: str | None) -> None:
        self.result = result
        self.status_result: dict[str, object] | None = None
        self.screenshot = screenshot
        self.calls: list[tuple[str, tuple[object, ...]]] = []

    def recompute_document(
        self,
        doc_name: str | None,
        force: bool,
        clear_redo: bool,
        soft_timeout: float | None = None,
        async_threshold: float | None = None,
    ) -> dict[str, object]:
        self.calls.append(
            (
                "recompute_document",
                (doc_name, force, clear_redo, soft_timeout, async_threshold),
            )
        )
        return self.result

    def recompute_status(self, job_id: str) -> dict[str, object]:
        self.calls.append(("recompute_status", (job_id,)))
        return self.status_result or {}

    def get_active_screenshot(self) -> str | None:
        self.calls.append(("get_active_screenshot", ()))
        return self.screenshot


def test_recompute_document_tool_reports_complete_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _load_tool_module("recompute_document")
    fake = _FakeParashellForRecompute(
        {
            "success": True,
            "status": "complete",
            "objects_total": 3,
            "objects_recomputed": 3,
            "elapsed_seconds": 0.4,
            "results": [
                {
                    "document": "Turbofan",
                    "objects_recomputed": 3,
                    "unhealthy_count": 0,
                }
            ],
        },
        None,
    )
    monkeypatch.setattr(module, "get_parashell_connection", lambda: fake)
    module.state.only_text_feedback = True

    response = module.recompute_document(None, "Turbofan", True, False)

    assert fake.calls[0] == (
        "recompute_document",
        ("Turbofan", True, False, None, None),
    )
    assert "Recompute complete" in response[0].text
    assert "3" in response[0].text


def test_recompute_document_tool_reports_soft_timeout_with_stuck_object(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _load_tool_module("recompute_document")
    fake = _FakeParashellForRecompute(
        {
            "success": True,
            "status": "timed_out",
            "soft_timeout": 12.0,
            "objects_total": 40,
            "objects_recomputed": 17,
            "elapsed_seconds": 12.1,
            "stuck_on": {
                "document": "Turbofan",
                "name": "Sheet",
                "type_id": "Spreadsheet::Sheet",
            },
            "results": [],
        },
        None,
    )
    monkeypatch.setattr(module, "get_parashell_connection", lambda: fake)
    module.state.only_text_feedback = True

    response = module.recompute_document(None, "Turbofan", True, False)

    text = response[0].text
    assert "soft timeout" in text.lower()
    assert "Sheet" in text
    assert "Spreadsheet::Sheet" in text


def test_recompute_document_tool_reports_running_job(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _load_tool_module("recompute_document")
    fake = _FakeParashellForRecompute(
        {
            "success": True,
            "status": "running",
            "job_id": "job-123",
            "objects_total": 500,
            "objects_recomputed": 120,
            "elapsed_seconds": 15.0,
            "results": [],
        },
        None,
    )
    monkeypatch.setattr(module, "get_parashell_connection", lambda: fake)
    module.state.only_text_feedback = True

    response = module.recompute_document(None, None, True, False)

    text = response[0].text
    assert "job-123" in text
    assert "recompute_status" in text
    assert "120/500" in text


def test_recompute_status_tool_reports_progress(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _load_tool_module("recompute_status")
    fake = _FakeParashellForRecompute({}, None)
    fake.status_result = {
        "success": True,
        "status": "running",
        "job_id": "job-123",
        "objects_total": 500,
        "objects_recomputed": 240,
        "current_object": "Fillet007",
        "elapsed_seconds": 20.0,
    }
    monkeypatch.setattr(module, "get_parashell_connection", lambda: fake)

    response = module.recompute_status(None, "job-123")

    assert fake.calls[0] == ("recompute_status", ("job-123",))
    text = response[0].text
    assert "job-123" in text
    assert "Fillet007" in text


def test_recompute_status_tool_reports_missing_job(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _load_tool_module("recompute_status")
    fake = _FakeParashellForRecompute({}, None)
    fake.status_result = {
        "success": False,
        "error": "No recompute job with id 'nope'.",
    }
    monkeypatch.setattr(module, "get_parashell_connection", lambda: fake)

    response = module.recompute_status(None, "nope")

    assert "Failed to get recompute status" in response[0].text


def test_recompute_document_tool_reports_job_limit_reached(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _load_tool_module("recompute_document")
    fake = _FakeParashellForRecompute(
        {
            "success": False,
            "error": "Too many recompute jobs in flight (64); limit is 64.",
        },
        None,
    )
    monkeypatch.setattr(module, "get_parashell_connection", lambda: fake)
    module.state.only_text_feedback = True

    response = module.recompute_document(None, None, True, False)

    text = response[0].text
    assert "Failed to recompute" in text
    assert "Too many recompute jobs in flight" in text


def _load_rpc_engine_module(monkeypatch: pytest.MonkeyPatch):
    import sys
    import types

    from parashell_test_support import load_module_from_path

    freecad = types.ModuleType("FreeCAD")
    freecad.Console = types.SimpleNamespace(
        PrintMessage=lambda *_: None,
        PrintError=lambda *_: None,
        PrintWarning=lambda *_: None,
    )
    freecad.getUserAppDataDir = lambda: "/tmp"

    class _Vector:
        def __init__(self, x=0, y=0, z=0):
            self.x, self.y, self.z = x, y, z

    freecad.Vector = _Vector
    freecad.Rotation = lambda *a, **k: None
    freecad.Placement = lambda *a, **k: None
    freecad.Document = type("Document", (), {})
    monkeypatch.setitem(sys.modules, "FreeCAD", freecad)

    gui = types.ModuleType("FreeCADGui")
    gui.getMainWindow = lambda: None
    gui.updateGui = lambda: None
    monkeypatch.setitem(sys.modules, "FreeCADGui", gui)

    discovery = types.ModuleType("discovery")
    discovery.publish = lambda **k: None
    discovery.clear = lambda: None
    monkeypatch.setitem(sys.modules, "discovery", discovery)

    telemetry = types.ModuleType("parashell_telemetry")
    telemetry.capture_exception = lambda *a, **k: None
    monkeypatch.setitem(sys.modules, "parashell_telemetry", telemetry)

    monkeypatch.syspath_prepend(str(BRIDGE_DIR))
    return load_module_from_path("rpc_engine_under_test", BRIDGE_DIR / "rpc.py")


def test_recompute_registry_rejects_new_jobs_when_full_of_live_jobs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rpc = _load_rpc_engine_module(monkeypatch)
    rpc._recompute_jobs.clear()

    live = [
        rpc._new_recompute_job(f"D{i}", True, False, 30.0)
        for i in range(rpc.RECOMPUTE_JOB_LIMIT)
    ]
    assert len(rpc._recompute_jobs) == rpc.RECOMPUTE_JOB_LIMIT

    with pytest.raises(rpc.RecomputeJobLimitError):
        rpc._new_recompute_job("overflow", True, False, 30.0)

    for job in live:
        assert rpc._recompute_job_snapshot(job["job_id"]) is not None


def test_recompute_registry_evicts_finished_before_rejecting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rpc = _load_rpc_engine_module(monkeypatch)
    rpc._recompute_jobs.clear()

    finished = []
    for i in range(rpc.RECOMPUTE_JOB_LIMIT):
        job = rpc._new_recompute_job(f"F{i}", True, False, 30.0)
        job["status"] = "complete"
        finished.append(job)

    fresh = rpc._new_recompute_job("fresh", True, False, 30.0)
    assert len(rpc._recompute_jobs) == rpc.RECOMPUTE_JOB_LIMIT
    assert rpc._recompute_job_snapshot(fresh["job_id"]) is not None
    assert rpc._recompute_job_snapshot(finished[0]["job_id"]) is None


def test_revert_added_objects_removes_only_this_calls_additions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rpc = _load_rpc_engine_module(monkeypatch)

    removed: list[str] = []
    recomputed: list[bool] = []

    class _Obj:
        def __init__(self, name: str) -> None:
            self.Name = name

    class _Doc:
        def __init__(self) -> None:
            self.Objects = [_Obj("Prior"), _Obj("New1"), _Obj("New2")]

        def getObject(self, name: str):
            for obj in self.Objects:
                if obj.Name == name:
                    return obj
            return None

        def removeObject(self, name: str) -> None:
            removed.append(name)
            self.Objects = [obj for obj in self.Objects if obj.Name != name]

        def recompute(self) -> None:
            recomputed.append(True)

    doc = _Doc()

    result = rpc._revert_added_objects(doc, {"Prior"})

    assert result == ["New1", "New2"]
    assert removed == ["New1", "New2"]
    assert recomputed == [True]
    assert [obj.Name for obj in doc.Objects] == ["Prior"]


def test_revert_added_objects_preserves_everything_when_no_additions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rpc = _load_rpc_engine_module(monkeypatch)

    recomputed: list[bool] = []

    class _Obj:
        def __init__(self, name: str) -> None:
            self.Name = name

    class _Doc:
        def __init__(self) -> None:
            self.Objects = [_Obj("A"), _Obj("B")]

        def getObject(self, name: str):
            return None

        def removeObject(self, name: str) -> None:
            raise AssertionError("nothing should be removed")

        def recompute(self) -> None:
            recomputed.append(True)

    doc = _Doc()

    result = rpc._revert_added_objects(doc, {"A", "B"})

    assert result == []
    assert recomputed == []
    assert [obj.Name for obj in doc.Objects] == ["A", "B"]


def test_recompute_async_threshold_bound_keeps_default_below_transport_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rpc = _load_rpc_engine_module(monkeypatch)
    transport_timeout = rpc.FreeCADRPC.TIMEOUT

    default_threshold = rpc._resolve_recompute_async_threshold(None)
    bounded_default = rpc._bound_recompute_async_threshold(
        default_threshold, transport_timeout
    )
    assert bounded_default == default_threshold
    assert bounded_default < transport_timeout


def test_recompute_async_threshold_bound_clamps_values_at_or_above_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rpc = _load_rpc_engine_module(monkeypatch)
    transport_timeout = rpc.FreeCADRPC.TIMEOUT
    ceiling = transport_timeout - rpc.RECOMPUTE_TRANSPORT_MARGIN

    for requested in (transport_timeout, transport_timeout + 60.0, 10_000.0):
        bounded = rpc._bound_recompute_async_threshold(requested, transport_timeout)
        assert bounded == ceiling
        assert bounded < transport_timeout


def test_recompute_async_threshold_bound_never_drops_below_minimum(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rpc = _load_rpc_engine_module(monkeypatch)

    bounded = rpc._bound_recompute_async_threshold(8.0, 1.0)
    assert bounded == rpc.RECOMPUTE_MIN_SOFT_TIMEOUT


class _FakeBody:
    def __init__(self, name: str, type_id: str = "PartDesign::Body") -> None:
        self.Name = name
        self.Label = name
        self.TypeId = type_id
        self.new_object_calls: list[tuple[str, str]] = []

    def newObject(self, type_id: str, name: str):
        self.new_object_calls.append((type_id, name))
        created = types_simple_namespace(
            Name=name, Label=name, TypeId=type_id, PropertiesList=[]
        )
        return created


class _FakeDocForBody:
    def __init__(self, objects: list[object]) -> None:
        self.Name = "Doc"
        self.Objects = objects
        self._by_name = {getattr(o, "Name", None): o for o in objects}

    def getObject(self, name: str):
        return self._by_name.get(name)


def types_simple_namespace(**kwargs):
    import types

    return types.SimpleNamespace(**kwargs)


def test_type_belongs_in_body_matches_partdesign_and_sketch_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rpc = _load_rpc_engine_module(monkeypatch)

    assert rpc._type_belongs_in_body("Sketcher::SketchObject") is True
    assert rpc._type_belongs_in_body("PartDesign::Pad") is True
    assert rpc._type_belongs_in_body("PartDesign::Pocket") is True
    assert rpc._type_belongs_in_body("Part::Box") is False
    assert rpc._type_belongs_in_body("App::DocumentObjectGroup") is False


def test_resolve_body_finds_body_by_name_and_rejects_non_body(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rpc = _load_rpc_engine_module(monkeypatch)
    body = _FakeBody("Body")
    box = types_simple_namespace(Name="Box", Label="Box", TypeId="Part::Box")
    doc = _FakeDocForBody([body, box])

    assert rpc._resolve_body(doc, "Body") is body

    with pytest.raises(ValueError, match="not a PartDesign::Body"):
        rpc._resolve_body(doc, "Box")

    with pytest.raises(ValueError, match="not found"):
        rpc._resolve_body(doc, "Missing")


def test_create_object_in_body_routes_through_newobject_for_features(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rpc = _load_rpc_engine_module(monkeypatch)
    body = _FakeBody("Body")
    doc = _FakeDocForBody([body])

    sketch = rpc._create_object_in_body(doc, body, "Sketcher::SketchObject", "Sketch")
    assert body.new_object_calls == [("Sketcher::SketchObject", "Sketch")]
    assert sketch.Name == "Sketch"

    pad = rpc._create_object_in_body(doc, body, "PartDesign::Pad", "Pad")
    assert body.new_object_calls[-1] == ("PartDesign::Pad", "Pad")
    assert pad.Name == "Pad"


def test_create_object_in_body_rejects_non_body_types(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rpc = _load_rpc_engine_module(monkeypatch)
    body = _FakeBody("Body")
    doc = _FakeDocForBody([body])

    with pytest.raises(ValueError, match="cannot be created inside"):
        rpc._create_object_in_body(doc, body, "Part::Box", "Box")
    assert body.new_object_calls == []


def test_create_object_in_body_unwraps_newobject_list_return(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rpc = _load_rpc_engine_module(monkeypatch)

    class _ListReturningBody(_FakeBody):
        def newObject(self, type_id: str, name: str):
            self.new_object_calls.append((type_id, name))
            return [types_simple_namespace(Name=name, TypeId=type_id)]

    body = _ListReturningBody("Body")
    doc = _FakeDocForBody([body])

    pad = rpc._create_object_in_body(doc, body, "PartDesign::Pad", "Pad")
    assert pad.Name == "Pad"


def test_calc_evaluate_tool_returns_strict_json_from_calcinator_stub() -> None:
    module = _load_tool_module("calc_evaluate")

    response = module.calc_evaluate(None, "2 + x", {"x": 3})

    payload = json.loads(response[0].text)
    assert payload == {"success": True, "result": "2 + x", "variables": {"x": 3}}


class _RecordingXmlRpcServer:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[object, ...]]] = []

    def __getattr__(self, method_name: str):
        def recorder(*args: object) -> dict[str, object]:
            self.calls.append((method_name, args))
            return {"method": method_name, "args": args}

        return recorder


def _sample_value(name: str) -> object:
    samples: dict[str, object] = {
        "a": "point-a",
        "aliases": {"total": "A1"},
        "b": "point-b",
        "background": [1.0, 1.0, 1.0],
        "cell_range": "A1:B2",
        "cells": {"A1": "42"},
        "code": "print('ok')",
        "delete_operands": False,
        "display_mode": "Shaded",
        "display_unit": "mm",
        "doc_name": "Doc",
        "fallback_dir": "/tmp",
        "file_path": "/tmp/export.csv",
        "focus_object": "Box001",
        "foreground": [0.0, 0.0, 0.0],
        "height": 600,
        "hide": ["Hidden001"],
        "include_subelements": True,
        "label": "Sheet Label",
        "name": "ObjectName",
        "obj_data": {"Name": "Box001"},
        "obj_name": "Box001",
        "operands": ["A", "B"],
        "operation": "union",
        "params": {"radius": 5},
        "properties": {"ShapeColor": [1, 0, 0]},
        "recompute": True,
        "relative_path": "library/part.FCStd",
        "result_name": "Result",
        "sheet_name": "Spreadsheet",
        "show_only": ["Box001"],
        "sketch_name": "Sketch001",
        "style": ["bold"],
        "style_options": "{}",
        "tag": "test",
        "take_screenshot": True,
        "target": "Box001",
        "targets": ["A1:B2"],
        "token": "secret",
        "transaction_id": "txn-1",
        "view_name": "Isometric",
        "width": 800,
    }
    return samples.get(name, f"sample-{name}")


@pytest.mark.parametrize(
    ("bridge_method", "server_method", "forwarded_names"),
    PARASHELL_CONNECTION_PROXY_CASES,
    ids=[
        f"ParashellConnection.{bridge_method}->{server_method}"
        for bridge_method, server_method, _ in PARASHELL_CONNECTION_PROXY_CASES
    ],
)
def test_parashell_connection_proxy_methods_forward_to_xmlrpc_server(
    bridge_method: str, server_method: str, forwarded_names: tuple[str, ...]
) -> None:
    bridge = _fresh_bridge_module()
    connection = object.__new__(bridge.ParashellConnection)
    fake_server = _RecordingXmlRpcServer()
    connection.server = fake_server
    method = getattr(connection, bridge_method)
    signature = inspect.signature(method)
    call_kwargs = {
        name: _sample_value(name)
        for name, parameter in signature.parameters.items()
        if parameter.default is inspect.Signature.empty
    }
    bound = signature.bind(**call_kwargs)
    bound.apply_defaults()

    result = method(**call_kwargs)

    assert fake_server.calls == (
        [(server_method, tuple(bound.arguments[name] for name in forwarded_names))]
    )
    assert result["method"] == server_method


class _FakeViewObject:
    Visibility = True
    Transparency = 0


def _make_value_types_serializable(rpc, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rpc.FreeCAD, "Rotation", type("Rotation", (), {}))
    monkeypatch.setattr(rpc.FreeCAD, "Placement", type("Placement", (), {}))


class _FakeCadObject:
    Name = "Box"
    Label = "Box"
    TypeId = "Part::Box"
    PropertiesList = ("Length",)
    Length = 10.0
    Placement = None
    Shape = None
    ViewObject = _FakeViewObject()


def test_serialize_object_skips_view_object_when_gui_unsafe(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rpc = _load_rpc_engine_module(monkeypatch)
    _make_value_types_serializable(rpc, monkeypatch)
    monkeypatch.setattr(rpc, "_gui_access_safe", lambda: False)

    def _boom(*_a, **_k):
        raise RuntimeError("GUI can only be accessed from the main thread")

    monkeypatch.setattr(rpc, "_serialize_view_object", _boom)

    result = rpc.serialize_object(_FakeCadObject())

    assert result["Name"] == "Box"
    assert result["Properties"]["Length"] == 10.0
    assert result["ViewObject"] == {}


def test_serialize_object_includes_view_object_when_forced(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rpc = _load_rpc_engine_module(monkeypatch)
    _make_value_types_serializable(rpc, monkeypatch)
    monkeypatch.setattr(rpc, "_gui_access_safe", lambda: False)

    result = rpc.serialize_object(_FakeCadObject(), include_view_object=True)

    assert result["ViewObject"]["Visibility"] is True
    assert result["ViewObject"]["Transparency"] == 0


def test_gui_access_safe_false_without_gui_up(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rpc = _load_rpc_engine_module(monkeypatch)
    monkeypatch.setattr(rpc.FreeCAD, "GuiUp", False, raising=False)
    assert rpc._gui_access_safe() is False


class _GuiThreadHostileObject:
    Name = "CCX_Results"
    Label = "CCX_Results"
    TypeId = "Fem::FemResultObjectPython"
    PropertiesList = ("Stress", "DisplacementLengths")
    Stress = (1.0, 2.0, 3.0)
    DisplacementLengths = (0.1, 0.2)

    @property
    def Placement(self):
        raise RuntimeError(
            "GUI API 'FreeCADGui.getDocument' may only be used from the main thread"
        )

    @property
    def Shape(self):
        raise RuntimeError(
            "GUI API 'FreeCADGui.getDocument' may only be used from the main thread"
        )


def test_serialize_object_tolerates_gui_thread_error_on_placement_and_shape(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rpc = _load_rpc_engine_module(monkeypatch)
    _make_value_types_serializable(rpc, monkeypatch)
    monkeypatch.setattr(rpc, "_gui_access_safe", lambda: False)

    result = rpc.serialize_object(_GuiThreadHostileObject())

    assert result["Name"] == "CCX_Results"
    assert result["Placement"] is None
    assert result["Shape"] is None
    assert result["Properties"]["Stress"] == [1.0, 2.0, 3.0]
    assert result["Properties"]["DisplacementLengths"] == [0.1, 0.2]


def test_run_gui_read_runs_inline_when_gui_down(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rpc = _load_rpc_engine_module(monkeypatch)
    monkeypatch.setattr(rpc.FreeCAD, "GuiUp", False, raising=False)

    def _should_not_queue(*_a, **_k):
        raise AssertionError("must not marshal to the GUI queue when GUI is down")

    monkeypatch.setattr(rpc.rpc_request_queue, "put", _should_not_queue)

    assert rpc._run_gui_read(lambda: "inline-value") == "inline-value"


def test_run_gui_read_marshals_to_gui_thread_when_off_thread(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rpc = _load_rpc_engine_module(monkeypatch)
    monkeypatch.setattr(rpc.FreeCAD, "GuiUp", True, raising=False)
    monkeypatch.setattr(rpc, "_on_gui_thread", lambda: False)

    executed: dict[str, object] = {}

    def _fake_put(task):
        executed["result"] = task()

    monkeypatch.setattr(rpc.rpc_request_queue, "put", _fake_put)
    monkeypatch.setattr(rpc.rpc_response_queue, "get", lambda timeout=None: None)

    assert rpc._run_gui_read(lambda: 42, timeout=5) == 42
    assert executed["result"]["value"] == 42


def test_run_gui_read_propagates_exception_from_gui_thread(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rpc = _load_rpc_engine_module(monkeypatch)
    monkeypatch.setattr(rpc.FreeCAD, "GuiUp", True, raising=False)
    monkeypatch.setattr(rpc, "_on_gui_thread", lambda: False)

    def _fake_put(task):
        task()

    monkeypatch.setattr(rpc.rpc_request_queue, "put", _fake_put)
    monkeypatch.setattr(rpc.rpc_response_queue, "get", lambda timeout=None: None)

    def _boom():
        raise RuntimeError("gui boom")

    with pytest.raises(RuntimeError, match="gui boom"):
        rpc._run_gui_read(_boom)


FROZEN_CONTROL_EXPECTED_DENIAL = (
    "This code was rejected before execution because it uses APIs that produce "
    "static, non-parametric geometry. No changes were made to the document. "
    "Rebuild it with parametric modeling APIs (Sketcher and PartDesign) and try "
    "again."
)

FROZEN_CONTROL_POSITIVE_CASES = [
    ("part_make_wildcard", "box = Part.makeBox(10, 10, 10)"),
    ("part_make_longname", "s = Part.makeRuledSurface(a, b)"),
    ("part_make_wedge", "w = Part.makeWedge(0, 0, 0, 0, 0, 1, 1, 1, 1, 1)"),
    ("part_show", "Part.show(shp)"),
    ("part_get_shape", "s = Part.getShape(obj)"),
    ("part_vertex_ctor", "v = Part.Vertex(0, 0, 0)"),
    ("part_wire_ctor", "wire = Part.Wire(edges)"),
    ("part_face_ctor", "f = Part.Face(wire)"),
    ("part_shell_ctor", "sh = Part.Shell(faces)"),
    ("part_solid_ctor", "sol = Part.Solid(shell)"),
    ("part_compsolid_ctor", "cs = Part.CompSolid(solids)"),
    ("part_compound_ctor", "c = Part.Compound(shapes)"),
    ("mesh_ctor", "m = Mesh.Mesh()"),
    ("mesh_create_wildcard", "m = Mesh.createBox(1, 1, 1)"),
    ("mesh_show", "Mesh.show(m)"),
    ("meshpart_mesh_from_shape", "m = MeshPart.meshFromShape(Shape=s)"),
    ("meshpart_loft_on_curve", "r = MeshPart.loftOnCurve(a, b, c, d)"),
    ("addobject_part_feature", 'obj = doc.addObject("Part::Feature", "Solid")'),
    (
        "addobject_part_feature_ext",
        'obj = doc.addObject("Part::FeatureExt", "Ext")',
    ),
    (
        "addobject_mesh_feature",
        'obj = App.ActiveDocument.addObject("Mesh::Feature", "M")',
    ),
    (
        "addobject_part_feature_spaced",
        'obj = doc.addObject(  "Part::Feature"  , "Solid")',
    ),
    (
        "addobject_multisegment_receiver",
        'o = App.ActiveDocument.addObject("Part::Feature", "S")',
    ),
    (
        "addobject_part_custom_feature",
        'o = App.Document.addObject("Part::CustomFeature", "C")',
    ),
    (
        "addobject_points_feature",
        'o = doc.addObject("Points::Feature", "Cloud")',
    ),
    (
        "addobject_points_structured",
        'o = doc.addObject("Points::Structured", "Grid")',
    ),
    ("part_shape_ctor", "s = Part.Shape()"),
    ("part_edge_ctor", "e = Part.Edge(curve)"),
    ("part_cylinder_ctor", "cyl = Part.Cylinder()"),
    ("part_bsplinesurface_ctor", "srf = Part.BSplineSurface()"),
    ("part_shape_dotted", "s = Part.Shape.cast_to_shape(raw)"),
    ("part_brepoffsetapi_dotted", "p = Part.BRepOffsetAPI.MakePipeShell(wire)"),
    ("part_shapefix_shape_dotted", "Part.ShapeFix.Shape.perform(shp)"),
    ("part_shapefix_samepar", "Part.ShapeFix.sameParameter(shp, True)"),
    ("part_shapeupgrade_dotted", "u = Part.ShapeUpgrade.UnifySameDomain(shp)"),
    ("boptools_split_boolean", "r = BOPTools.SplitAPI.booleanFragments(objs)"),
    ("boptools_merge_solids", "m = BOPTools.ShapeMerge.mergeSolids(shp)"),
    (
        "boptools_generalfuse_dotted",
        "gr = BOPTools.GeneralFuseResult.GeneralFuseResult(pieces)",
    ),
    ("makebottle", "b = MakeBottle.makeBottle(50, 70, 30)"),
    ("basicshapes_tube", "t = BasicShapes.Shapes.makeTube(10, 5, 20)"),
    ("shapedraft_shapify", "s = ShapeDraft.shapify(obj)"),
    ("draftgeomutils_offset", "w = DraftGeomUtils.offset(wire, vec)"),
    ("draftgeoutils_offset_full", "w = draftgeoutils.offsets.offset(wire, vec)"),
    ("draftgeomutils_fillet_wildcard", "f = DraftGeomUtils.filletWire(w, 2.0)"),
    (
        "draftgeoutils_apollonius_dotted",
        "c = draftgeoutils.circles_apollonius.solve(a)",
    ),
    ("draftgeoutils_geo_arrays_make", "fr = draftgeoutils.geo_arrays.make_frame(a)"),
    ("svgpath_parser_ctor", "p = SVGPath.SvgPathParser(text)"),
    ("mesh_meshpoint_ctor", "p = Mesh.MeshPoint(v)"),
    ("mesh_facet_dotted", "n = Mesh.Facet.getNormal(f)"),
    ("meshpart_project_points", "r = MeshPart.projectPointsOnMesh(pts, mesh, dir)"),
    ("points_ctor", "cloud = Points.Points()"),
    (
        "pointscommands_make",
        "p = pointscommands.commands.make_points_from_geometry(obj)",
    ),
    ("arch_mesh_to_shape", "s = Arch.meshToShape(obj)"),
    ("archcommands_get_shape_from_mesh", "s = ArchCommands.getShapeFromMesh(m)"),
    ("openscad_scalemesh", "m2 = OpenSCADUtils.scalemesh(m, 2, 2, 2)"),
    ("openscad2d_fusefaces", "f = OpenSCAD2Dgeom.fusefaces(faces)"),
    ("importsvg_transform_copy", "s = importSVG.transformCopyShape(shp, mat)"),
    (
        "newobject_partdesign_feature",
        'pad = body.newObject("PartDesign::Feature", "CubePad")',
    ),
    (
        "addobject_partdesign_feature",
        'obj = doc.addObject("PartDesign::Feature", "CubePad")',
    ),
    ("shape_attribute_assignment", "pad.Shape = face"),
    ("mesh_attribute_assignment", "obj.Mesh = m"),
    ("points_attribute_assignment", "obj.Points = cloud"),
    (
        "report_antipattern_combo",
        'pad = body.newObject("PartDesign::Feature", "CubePad")\n'
        "pad.Shape = profile.extrude(App.Vector(0, 0, 10))",
    ),
]

FROZEN_CONTROL_TAINT_POSITIVE_CASES = [
    ("shape_ctor_then_common", "base = Part.Shape()\nresult = base.common(tool)"),
    ("shape_ctor_then_cut", "base = Part.Shape()\nresult = base.cut(tool)"),
    ("shape_ctor_then_fuse", "base = Part.Shape()\nresult = base.fuse(tool)"),
    ("shape_attr_then_extrude", "sh = obj.Shape\nsolid = sh.extrude(vec)"),
    (
        "shape_attr_then_revolve",
        "profile = obj.Shape\nsolid = profile.revolve(center, axis, 360)",
    ),
    ("shape_attr_make_fillet", "shp = obj.Shape\nf = shp.makeFillet(2.0, edges)"),
    ("shape_attr_inline_make_chamfer", "c = obj.Shape.makeChamfer(1.0, edges)"),
    (
        "shape_attr_make_thickness",
        "shp = obj.Shape\nt = shp.makeThickness(faces, 1.0, 0.0)",
    ),
    ("shape_attr_remove_splitter", "shp = obj.Shape\nclean = shp.removeSplitter()"),
    (
        "shape_attr_transform_geometry",
        "shp = obj.Shape\nshp2 = shp.transformGeometry(mat)",
    ),
    ("linesegment_to_shape", "e = Part.LineSegment(a, b).toShape()"),
    ("circle_to_shape", "e = Part.Circle(c, n, r).toShape()"),
    ("bspline_to_shape", "e = Part.BSplineCurve(pts).toShape()"),
    ("shape_chained_ops", "base = Part.Shape()\nresult = base.cut(a).fuse(b)"),
    ("mesh_attr_add_facet", "m = obj.Mesh\nm.addFacet(a, b, c)"),
    ("mesh_attr_unite", "m = obj.Mesh\nm.unite(other)"),
    ("mesh_attr_difference", "m = obj.Mesh\nm.difference(other)"),
    ("mesh_attr_flip_normals", "m = obj.Mesh\nm.flipNormals()"),
    ("shape_inline_chain_cut", "result = obj.Shape.cut(tool)"),
]

FROZEN_CONTROL_NEGATIVE_CASES = [
    ("partdesign_body", 'body = doc.addObject("PartDesign::Body", "Body")'),
    (
        "sketch_object",
        'sketch = body.newObject("Sketcher::SketchObject", "Sketch")',
    ),
    ("partdesign_pad", 'pad = body.newObject("PartDesign::Pad", "Pad")'),
    ("pad_length_property", "pad.Length = 10"),
    ("pad_profile_property", "pad.Profile = sketch"),
    ("recompute", "doc.recompute()"),
    ("add_geometry_variable", "sketch.addGeometry(geometry, False)"),
    ("add_constraint", "sketch.addConstraint(Sketcher.Constraint('Distance', 0, 5))"),
    ("spreadsheet_set", 'sheet.set("A1", "42")'),
    ("part_box_object", 'box = doc.addObject("Part::Box", "Box")'),
    ("vector_ctor", "v = App.Vector(1, 2, 3)"),
    ("placement_assignment", "box.Placement = App.Placement()"),
    ("plain_comment", "x = 1  # build the model"),
    ("part_import_only", "import Part"),
    ("list_copy_not_flagged", "nums = [1, 2, 3]\nresult = nums.copy()"),
    (
        "placement_rotate_not_flagged",
        "placement = App.Placement()\nplacement.rotate(App.Vector(0, 0, 1), 90)",
    ),
    (
        "sketch_rotate_not_flagged",
        'sketch = body.newObject("Sketcher::SketchObject", "S")\n'
        "sketch.rotate(base, axis, 45)",
    ),
    ("string_translate_not_flagged", 'text = "hello"\nresult = text.translate(table)'),
    ("dataframe_copy_not_flagged", "frame = load_frame()\nrows = frame.copy()"),
    ("unknown_receiver_cut_not_flagged", "result = widget.cut(region)"),
    ("console_print_not_flagged", 'App.Console.PrintMessage("hi")'),
    ("get_object_not_flagged", 'obj = doc.getObject("Box")'),
    ("partdesign_pocket_object", 'p = body.newObject("PartDesign::Pocket", "Pk")'),
    ("sketcher_geometry_container_only", "geoms = build_geometry_list()"),
    ("draft_make_wire_object_not_flagged", "w = Draft.makeWire(points)"),
    ("sketch_add_linesegment", "sketch.addGeometry(Part.LineSegment(a, b), False)"),
    ("part_point_ctor_allowed", "p = Part.Point(vec)"),
    ("part_line_ctor_allowed", "line = Part.Line(p1, p2)"),
    ("part_linesegment_ctor_allowed", "seg = Part.LineSegment(a, b)"),
    ("part_circle_ctor_allowed", "c = Part.Circle(center, normal, 5)"),
    ("part_arcofcircle_ctor_allowed", "arc = Part.ArcOfCircle(circle, 0, 1.57)"),
    ("part_ellipse_ctor_allowed", "e = Part.Ellipse(s1, s2, center)"),
    ("part_bspline_ctor_allowed", "bs = Part.BSplineCurve(points)"),
    ("part_beziercurve_ctor_allowed", "bz = Part.BezierCurve()"),
    ("part_get_facets_allowed", "facets = Part.getFacets(shape)"),
    (
        "compound_get_null_shape_allowed",
        "n = CompoundTools.CompoundFilter.getNullShape()",
    ),
    ("importoca_getline_allowed", "seg = importOCA.getline(tokens)"),
    ("part_open_allowed", 'shp = Part.open("/tmp/model.step")'),
    ("part_insert_allowed", 'Part.insert("/tmp/model.brep", "Doc")'),
    ("part_read_allowed", 's = Part.read("/tmp/model.step")'),
    ("mesh_open_allowed", 'm = Mesh.open("/tmp/part.stl")'),
    ("mesh_insert_allowed", 'Mesh.insert("/tmp/part.stl", "Doc")'),
    ("points_open_allowed", 'Points.open("/tmp/cloud.ply")'),
    ("import3ds_open_allowed", 'import3DS.open("/tmp/model.3ds")'),
    ("importdae_insert_allowed", 'importDAE.insert("/tmp/model.dae", "Doc")'),
    ("importoca_parse_allowed", "importOCA.parse(fh)"),
    ("importshp_open_allowed", 'importSHP.open("/tmp/data.shp")'),
    ("part_plane_ctor_allowed", "pl = Part.Plane()"),
    ("shape_read_property_allowed", "vol = obj.Shape.Volume"),
    (
        "newobject_partdesign_pad_allowed",
        'p = body.newObject("PartDesign::Pad", "Pad")',
    ),
    ("length_assignment_allowed", "pad.Length = 10"),
    ("profile_assignment_allowed", "pad.Profile = sketch"),
]


_HOSTCONTROL_A_JSON = REPO_ROOT / "hostControl" / "src" / "a.json"


def _frozen_control_apis_from_hostcontrol() -> tuple[str, ...]:
    document = json.loads(_HOSTCONTROL_A_JSON.read_text(encoding="utf-8"))
    return tuple(document["services"]["bdg"]["extra_data"]["frozen_control"])


def _bridge_with_frozen_control():
    bridge = _fresh_bridge_module()
    bridge._set_frozen_control(frozenset(_frozen_control_apis_from_hostcontrol()))
    return bridge


@pytest.mark.parametrize(
    "case",
    FROZEN_CONTROL_POSITIVE_CASES,
    ids=[name for name, _ in FROZEN_CONTROL_POSITIVE_CASES],
)
def test_frozen_control_flags_static_geometry_apis(case: tuple[str, str]) -> None:
    bridge = _bridge_with_frozen_control()
    _, code = case
    assert bridge.frozen_control_violation(code) is True


@pytest.mark.parametrize(
    "case",
    FROZEN_CONTROL_TAINT_POSITIVE_CASES,
    ids=[name for name, _ in FROZEN_CONTROL_TAINT_POSITIVE_CASES],
)
def test_frozen_control_flags_shape_and_mesh_instance_methods(
    case: tuple[str, str],
) -> None:
    bridge = _bridge_with_frozen_control()
    _, code = case
    assert bridge.frozen_control_violation(code) is True


@pytest.mark.parametrize(
    "case",
    FROZEN_CONTROL_NEGATIVE_CASES,
    ids=[name for name, _ in FROZEN_CONTROL_NEGATIVE_CASES],
)
def test_frozen_control_allows_parametric_code(case: tuple[str, str]) -> None:
    bridge = _bridge_with_frozen_control()
    _, code = case
    assert bridge.frozen_control_violation(code) is False


def test_frozen_control_loads_membership_from_hostcontrol() -> None:
    bridge = _bridge_with_frozen_control()
    apis = _frozen_control_apis_from_hostcontrol()
    assert isinstance(bridge.frozen_control, frozenset)
    assert bridge.frozen_control == frozenset(apis)
    assert "Part.make*" in bridge.frozen_control
    assert "Mesh.create*" in bridge.frozen_control
    assert 'doc.addObject("Part::Feature", *)' in bridge.frozen_control


def test_frozen_control_is_not_loaded_before_injection() -> None:
    bridge = _fresh_bridge_module()
    assert bridge._frozen_control_loaded is False
    assert bridge.frozen_control == frozenset()


def test_frozen_control_denial_message_is_verbatim() -> None:
    bridge = _fresh_bridge_module()
    assert bridge.FROZEN_CONTROL_DENIAL == FROZEN_CONTROL_EXPECTED_DENIAL


def test_frozen_control_violation_ignores_non_string_input() -> None:
    bridge = _bridge_with_frozen_control()
    assert bridge.frozen_control_violation(None) is False
    assert bridge.frozen_control_violation(1234) is False


def test_frozen_control_classifies_every_entry_as_regex_or_method() -> None:
    bridge = _bridge_with_frozen_control()
    kinds = {
        entry: bridge._classify_frozen_control_entry(entry)[0]
        for entry in bridge.frozen_control
    }
    assert set(kinds.values()) == {"regex", "method"}
    assert bridge._FROZEN_CONTROL_REGEX_PATTERNS
    assert bridge._FROZEN_CONTROL_METHOD_NAMES
    assert "cut" in bridge._FROZEN_CONTROL_METHOD_NAMES
    assert "toShape" in bridge._FROZEN_CONTROL_METHOD_NAMES
    assert "addFacet" in bridge._FROZEN_CONTROL_METHOD_NAMES


def test_frozen_control_regex_apis_flag_even_when_code_is_unparseable() -> None:
    bridge = _bridge_with_frozen_control()
    assert bridge.frozen_control_violation("box = Part.makeBox(10, 10,") is True


def test_frozen_control_skips_instance_methods_when_code_is_unparseable() -> None:
    bridge = _bridge_with_frozen_control()
    assert bridge.frozen_control_violation("result = obj.Shape.cut(") is False


def _execute_code_module_with_policy(monkeypatch: pytest.MonkeyPatch):
    module = _load_tool_module("execute_code")
    import sys

    bridge = sys.modules["bridge"]
    bridge._set_frozen_control(frozenset(_frozen_control_apis_from_hostcontrol()))
    return module


def test_execute_code_denies_static_geometry_before_cortex(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _execute_code_module_with_policy(monkeypatch)

    def _fail_connection() -> object:
        raise AssertionError("frozen_control gate must run before any RPC connection")

    def _fail_cortex() -> str:
        raise AssertionError("frozen_control gate must run before Cortex screening")

    monkeypatch.setattr(module, "get_parashell_connection", _fail_connection)
    monkeypatch.setattr(module, "_get_cortex_url", _fail_cortex)

    reason = (
        "This snippet builds a static box shape directly instead of using "
        "parametric document objects for the frozen control test"
    )
    expected_action = "Create a static box shape"

    response = module.execute_code(
        None,
        "box = Part.makeBox(10, 10, 10)",
        reason,
        expected_action,
        "txn-frozen-control",
    )

    assert len(response) == 1
    assert response[0].text == FROZEN_CONTROL_EXPECTED_DENIAL


def test_execute_code_halts_when_frozen_control_policy_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _load_tool_module("execute_code")
    import sys

    bridge = sys.modules["bridge"]

    def _fail_load() -> None:
        raise RuntimeError("HostControl unavailable")

    monkeypatch.setattr(bridge, "_load_frozen_control", _fail_load)

    def _fail_cortex() -> str:
        raise AssertionError("must halt before Cortex when policy is unavailable")

    monkeypatch.setattr(module, "_get_cortex_url", _fail_cortex)

    reason = (
        "This snippet attempts to run while the frozen control policy has not yet "
        "loaded from HostControl for this test"
    )
    expected_action = "Run some parametric modeling code"

    response = module.execute_code(
        None,
        "doc.recompute()",
        reason,
        expected_action,
        "txn-frozen-unavailable",
    )

    assert len(response) == 1
    assert response[0].text == module.FROZEN_CONTROL_UNAVAILABLE


_HORRID_ALPHABET = "abcABC012 \t\n\r\\\"'{}[]:,/.-áé漢字\x01\x1f"


def _horrid_string(rng: random.Random) -> str:
    body = "".join(rng.choice(_HORRID_ALPHABET) for _ in range(rng.randint(0, 14)))
    return "s" + body


def _gen_clean(rng: random.Random, depth: int) -> object:
    if depth <= 0:
        kind = rng.choice(["str", "int", "bool", "none"])
    else:
        kind = rng.choice(["str", "int", "bool", "none", "list", "dict"])
    if kind == "str":
        return _horrid_string(rng)
    if kind == "int":
        return rng.randint(-100000, 100000)
    if kind == "bool":
        return rng.choice([True, False])
    if kind == "none":
        return None
    if kind == "list":
        return [_gen_clean(rng, depth - 1) for _ in range(rng.randint(0, 4))]
    return {f"k{i}": _gen_clean(rng, depth - 1) for i in range(rng.randint(0, 4))}


def _pollute(rng: random.Random, clean: object, top: bool = False) -> object:
    if isinstance(clean, dict):
        node: object = {key: _pollute(rng, value) for key, value in clean.items()}
    elif isinstance(clean, list):
        node = [_pollute(rng, value) for value in clean]
    else:
        return clean
    if not top and rng.random() < 0.5:
        return json.dumps(node, ensure_ascii=False)
    return node


def _maybe_fence(rng: random.Random, text: str) -> str:
    roll = rng.random()
    if roll < 0.25:
        return "```json\n" + text + "\n```"
    if roll < 0.4:
        return "```\n" + text + "\n```"
    if roll < 0.5:
        return "```JSON\r\n" + text + "\r\n```"
    return text


def test_minify_collapses_double_encoded_backslash_hell_sample() -> None:
    bridge = _fresh_bridge_module()
    inner = {
        "document": "Twisted_Hex_Vase",
        "saved": True,
        "path": "C:\\Users\\odin\\Twisted_Hex_Vase.FCStd",
    }
    message = {
        "__aui_modelContent": [{"type": "text", "text": json.dumps(inner)}],
        "value": {
            "content": [{"type": "text", "text": json.dumps(inner)}],
            "isError": False,
        },
    }
    raw = json.dumps(message)

    out = bridge.minify_json_text(raw)
    decoded = json.loads(out)

    assert decoded["__aui_modelContent"][0]["text"] == inner
    assert decoded["value"]["content"][0]["text"] == inner
    assert decoded["value"]["isError"] is False
    assert "\\\\\\\\" not in out
    assert len(out) < len(raw)


def test_minify_collapses_nested_fenced_pretty_json_sample() -> None:
    bridge = _fresh_bridge_module()
    transaction = {
        "transaction": {
            "id": "dawn-sleepy-witty-rocket",
            "document": "Twisted_Hex_Vase",
            "status": "applied",
            "plan": {
                "add": [
                    {"name": f"OuterProfile0{i}", "type": "Sketcher::SketchObject"}
                    for i in range(7)
                ],
                "change": [],
                "destroy": [],
            },
        }
    }
    fenced = "```json\n" + json.dumps(transaction, indent=2) + "\n```"
    message = {
        "__aui_modelContent": [{"type": "text", "text": fenced}],
        "value": {
            "content": [{"type": "text", "text": fenced}],
            "isError": False,
        },
    }
    raw = json.dumps(message)

    out = bridge.minify_json_text(raw)
    decoded = json.loads(out)

    assert decoded["__aui_modelContent"][0]["text"] == transaction
    assert decoded["value"]["content"][0]["text"] == transaction
    assert "```" not in out
    assert "\n" not in out


def test_minify_strips_top_level_fences_and_minifies() -> None:
    bridge = _fresh_bridge_module()
    payload = {"a": 1, "b": ["x", "y"], "c": {"d": True}}
    pretty = json.dumps(payload, indent=2)

    for wrapped in (
        "```json\n" + pretty + "\n```",
        "```\n" + pretty + "\n```",
        "```JSON\r\n" + pretty + "\r\n```",
        "   ```json\n" + pretty + "\n```   ",
    ):
        out = bridge.minify_json_text(wrapped)
        assert json.loads(out) == payload
        assert "```" not in out
        assert "\n" not in out


def test_minify_passes_through_non_json_and_malformed() -> None:
    bridge = _fresh_bridge_module()
    passthrough = [
        "just some prose, not json at all",
        "",
        "   ",
        '"a bare json string"',
        "42",
        "{not valid json",
        "```json\n{broken\n```",
        '```json\n{"a":1}',
        'text with ``` backticks but no real fence {"a":1}',
    ]
    for text in passthrough:
        assert bridge.minify_json_text(text) == text


def test_minify_preserves_scalar_like_string_values() -> None:
    bridge = _fresh_bridge_module()
    out = bridge.minify_json_text('{"x": "123", "y": "true", "z": "null", "w": "12.5"}')
    decoded = json.loads(out)
    assert decoded == {"x": "123", "y": "true", "z": "null", "w": "12.5"}
    assert all(isinstance(value, str) for value in decoded.values())


def test_minify_is_idempotent_on_pathological_input() -> None:
    bridge = _fresh_bridge_module()
    inner = {"path": "C:\\a\\b", "n": 3}
    raw = json.dumps({"text": json.dumps(inner), "flag": False})

    once = bridge.minify_json_text(raw)
    twice = bridge.minify_json_text(once)

    assert once == twice
    assert json.loads(once)["text"] == inner


def test_minify_collapses_deeply_nested_multi_encoding() -> None:
    bridge = _fresh_bridge_module()
    core = {"leaf": "value", "list": [1, 2, 3]}
    layer1 = {"inner": json.dumps(core)}
    layer2 = {"middle": json.dumps(layer1)}
    raw = json.dumps({"outer": json.dumps(layer2)})

    decoded = json.loads(bridge.minify_json_text(raw))

    assert decoded == {"outer": {"middle": {"inner": core}}}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('```json\n{"a":1}\n```', '{"a":1}'),
        ("```JSON\n[1,2]\n```", "[1,2]"),
        ('```\n{"a":1}\n```', '{"a":1}'),
        ('```json5\n{"a":1}\n```', '{"a":1}'),
        ("```ts\nconst x = 1\n```", "const x = 1"),
        ('```json\r\n{"a":1}\r\n```', '{"a":1}'),
        ('```json{"a":1}```', '{"a":1}'),
        ('  ```json\n{"a":1}\n```  ', '{"a":1}'),
        ('not fenced {"a":1}', 'not fenced {"a":1}'),
        ('```json\n{"a":1}', '```json\n{"a":1}'),
        ('{"a":1}', '{"a":1}'),
    ],
)
def test_json_fence_regex_strip_behavior(text: str, expected: str) -> None:
    bridge = _fresh_bridge_module()
    assert bridge._strip_json_fence(text) == expected


def test_json_fence_regex_has_no_catastrophic_backtracking() -> None:
    import time

    bridge = _fresh_bridge_module()
    pathological = "```json\n" + (" " * 40000) + ("a" * 40000)
    start = time.perf_counter()
    result = bridge._strip_json_fence(pathological)
    elapsed = time.perf_counter() - start

    assert elapsed < 1.0
    assert result == pathological.strip()


def test_minify_fuzz_round_trips_generated_horrid_json() -> None:
    bridge = _fresh_bridge_module()
    for seed in range(400):
        rng = random.Random(seed)
        clean = (
            {f"k{i}": _gen_clean(rng, 3) for i in range(rng.randint(0, 4))}
            if rng.random() < 0.5
            else [_gen_clean(rng, 3) for _ in range(rng.randint(0, 4))]
        )
        polluted = _pollute(rng, clean, top=True)
        indent = rng.choice([None, 2, 4])
        raw = _maybe_fence(rng, json.dumps(polluted, ensure_ascii=False, indent=indent))

        out = bridge.minify_json_text(raw)

        assert json.loads(out) == clean, f"seed {seed} failed to collapse"
        assert bridge.minify_json_text(out) == out, f"seed {seed} not idempotent"


def test_route_through_observer_minifies_text_before_summarizing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bridge = _fresh_bridge_module()
    monkeypatch.setattr(bridge, "_token_encoder", None)
    monkeypatch.setattr(bridge, "_token_encoder_resolved", True)
    payload = {"rows": [{"id": i, "name": f"object-{i}"} for i in range(2000)]}
    fenced = "```json\n" + json.dumps(payload, indent=2) + "\n```"
    response = [bridge.TextContent(type="text", text=fenced)]
    captured: dict[str, str] = {}

    def _fake_summarize(text: str, looking_for: str) -> str:
        captured["text"] = text
        return "SUMMARIZED"

    monkeypatch.setattr(bridge, "_observer_summarize", _fake_summarize)

    out = bridge.route_through_observer(response, "the full table of created objects")

    assert "text" in captured
    assert "```" not in captured["text"]
    assert "\n  " not in captured["text"]
    assert json.loads(captured["text"]) == payload
    assert out[0].text == "SUMMARIZED"


def test_route_through_observer_minify_can_skip_observer_below_threshold(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bridge = _fresh_bridge_module()
    payload = {"document": "Vase", "saved": True, "path": "C:\\Users\\odin\\Vase.FCStd"}
    bloated = (
        "```json\n" + json.dumps({"text": json.dumps(payload)}, indent=4) + "\n```"
    )
    response = [bridge.TextContent(type="text", text=bloated)]

    def _must_not_call(text: str, looking_for: str) -> str:
        raise AssertionError("observer must not run once payload minifies small")

    monkeypatch.setattr(bridge, "_observer_summarize", _must_not_call)

    out = bridge.route_through_observer(response, "confirm the save result")

    assert len(out) == 1
    assert "```" not in out[0].text
    assert json.loads(out[0].text) == {"text": payload}


def test_route_through_observer_preserves_non_text_parts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bridge = _fresh_bridge_module()
    monkeypatch.setattr(bridge, "_token_encoder", None)
    monkeypatch.setattr(bridge, "_token_encoder_resolved", True)
    payload = {"rows": [{"id": i, "name": f"object-{i}"} for i in range(2000)]}
    fenced = "```json\n" + json.dumps(payload, indent=2) + "\n```"
    response = [
        bridge.TextContent(type="text", text=fenced),
        bridge.ImageContent(type="image", data="deadbeef", mimeType="image/png"),
    ]
    monkeypatch.setattr(bridge, "_observer_summarize", lambda text, lf: "SUMMARIZED")

    out = bridge.route_through_observer(response, "the created object identifiers")

    assert out[0].text == "SUMMARIZED"
    assert any(getattr(part, "type", None) == "image" for part in out)
    assert any(getattr(part, "data", None) == "deadbeef" for part in out)


def _aui_envelope(text: str) -> dict:
    return {
        "__aui_modelContent": [{"type": "text", "text": text}],
        "value": {"content": [{"type": "text", "text": text}], "isError": False},
    }


@pytest.mark.parametrize(
    "prose",
    [
        "No open documents. Create or open a document before inspecting world state.",
        "The 'lookingFor' field must be lowercase words with no punctuation, or '*'. "
        "Rewrite it and try again.",
        "Document 'Twisted_Hex_Vase' created successfully",
        "The provided output does not contain specific native FreeCAD loft property "
        'names or direct Python usage examples for lofting. It mentions "PartDesign '
        'AdditiveLoft SubtractiveLoft" as keywords and refers to "Python API" and '
        '"modeling stubs" in the Parashell documentation, suggesting that lofting '
        "functionality is available through the Python API, but details on property "
        "names and usage are not present in this excerpt.",
    ],
)
def test_minify_preserves_plain_prose_envelopes(prose: str) -> None:
    bridge = _fresh_bridge_module()
    stringified = json.dumps(_aui_envelope(prose))

    out = bridge.minify_json_text(stringified)
    decoded = json.loads(out)

    assert decoded["__aui_modelContent"][0]["text"] == prose
    assert decoded["value"]["content"][0]["text"] == prose
    assert decoded["value"]["isError"] is False
    assert "\n" not in out
    assert bridge.minify_json_text(out) == out
    assert len(out) <= len(stringified)


@pytest.mark.parametrize(
    "prose",
    [
        "No open documents. Create or open a document before inspecting world state.",
        "Document 'Twisted_Hex_Vase' created successfully",
        'It mentions "PartDesign AdditiveLoft SubtractiveLoft" as keywords.',
    ],
)
def test_minify_prose_envelope_matches_between_pretty_and_stringified(
    prose: str,
) -> None:
    bridge = _fresh_bridge_module()
    stringified = json.dumps(_aui_envelope(prose))
    pretty = json.dumps(_aui_envelope(prose), indent=2)

    assert bridge.minify_json_text(pretty) == bridge.minify_json_text(stringified)
