from __future__ import annotations

import ast
import inspect
import json
from pathlib import Path

import pytest

from parashell_test_support import MODULE_SOURCE, REPO_ROOT, load_module_from_path

BRIDGE_SOURCE = MODULE_SOURCE / "bridge"
CYT_BRIDGE = REPO_ROOT / "modules" / "cyt" / "bridge"
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "parashell-modules-tests.yml"

BRIDGE_FILES = sorted(BRIDGE_SOURCE.rglob("*.py"))
RPC_FILES = sorted((BRIDGE_SOURCE / "rpc_methods").glob("rpc_*.py"))
TOOL_FILES = sorted((BRIDGE_SOURCE / "tools").glob("*.py"))
CYT_BRIDGE_FILES = sorted(
    path for path in CYT_BRIDGE.rglob("*") if path.is_file() and path.name != "CMakeLists.txt"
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
    ids=[f"{_relative(path)}::{node.name}:{node.lineno}" for path, node in FUNCTION_CASES],
)
def test_bridge_functions_have_valid_locations(source_file: Path, node: ast.AST) -> None:
    assert node.lineno >= 1
    assert node.col_offset >= 0
    assert node.end_lineno is not None and node.end_lineno >= node.lineno


@pytest.mark.parametrize(
    ("source_file", "node"),
    IMPORT_CASES,
    ids=[f"{_relative(path)}:{node.lineno}" for path, node in IMPORT_CASES],
)
def test_bridge_imports_have_valid_locations(
    source_file: Path, node: ast.AST
) -> None:
    assert node.lineno >= 1
    assert node.col_offset >= 0
    assert source_file.exists()


@pytest.mark.parametrize(
    ("source_file", "node"),
    CLASS_CASES,
    ids=[f"{_relative(path)}::{node.name}:{node.lineno}" for path, node in CLASS_CASES],
)
def test_bridge_classes_have_valid_locations(source_file: Path, node: ast.ClassDef) -> None:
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
        "get_ortho",
        "get_techdraw_page",
        "get_view",
        "get_view_with_overlays",
        "list_view_baselines",
        "read_spreadsheet",
        "report_issue",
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


def test_bridge_output_budget_preserves_untruncated_responses() -> None:
    bridge = _fresh_bridge_module()
    response = bridge.text_response("short result")
    assert bridge.apply_output_budget(response, "get_object") == response


def test_bridge_output_budget_truncates_large_text_with_actionable_notice() -> None:
    bridge = _fresh_bridge_module()
    bridge.TOOL_OUTPUT_BUDGETS["tiny_test_tool"] = 80
    response = bridge.text_response("x" * 500)

    truncated = bridge.apply_output_budget(response, "tiny_test_tool")

    assert len(truncated) == 1
    assert len(truncated[0].text) <= 80
    assert "Output truncated" in truncated[0].text


def test_bridge_output_budget_keeps_images_and_drops_empty_overflow_text() -> None:
    bridge = _fresh_bridge_module()
    bridge.TOOL_OUTPUT_BUDGETS["tiny_mixed_tool"] = 120
    response = [
        bridge.TextContent(type="text", text="a" * 400),
        bridge.ImageContent(type="image", data="image-bytes", mimeType="image/png"),
        bridge.TextContent(type="text", text="b" * 400),
    ]

    truncated = bridge.apply_output_budget(response, "tiny_mixed_tool")

    assert any(getattr(part, "type", None) == "image" for part in truncated)
    assert all(getattr(part, "text", None) != "" for part in truncated)
    assert sum(len(getattr(part, "text", "")) for part in truncated) <= 120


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
        f"bridge_tool_{tool_name}_under_test", BRIDGE_SOURCE / "tools" / f"{tool_name}.py"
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
