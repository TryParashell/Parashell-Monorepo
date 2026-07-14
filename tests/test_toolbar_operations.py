from __future__ import annotations

import ast
import re
import sys
import types
from pathlib import Path

import pytest

from parashell_test_support import BRIDGE_DIR, load_module_from_path


class ImmediateQueue:
    def __init__(self) -> None:
        self.value = None

    def put(self, task) -> None:
        self.value = task()

    def get(self, timeout=None):
        return self.value


class FakeCommand:
    def __init__(self, active: bool = True) -> None:
        self.active = active
        self.indices = []

    def isActive(self) -> bool:
        return self.active

    def run(self, index: int) -> None:
        self.indices.append(index)


def _load_toolbar_rpc(monkeypatch: pytest.MonkeyPatch, command=None):
    registry = {}
    rpc = types.ModuleType("rpc")
    rpc.Any = object
    rpc.FreeCAD = types.SimpleNamespace(
        Console=types.SimpleNamespace(PrintError=lambda *_: None)
    )
    rpc.FreeCADGui = types.SimpleNamespace(
        Command=types.SimpleNamespace(get=lambda _: command, update=lambda: None),
        activeView=lambda: None,
        listWorkbenches=lambda: {},
        activateWorkbench=lambda _: False,
    )
    rpc._list_to_color = lambda value: tuple(float(channel) for channel in value)
    rpc.rpc_method = lambda function: registry.setdefault(function.__name__, function)
    rpc.rpc_request_queue = ImmediateQueue()
    rpc.rpc_response_queue = rpc.rpc_request_queue
    monkeypatch.setitem(sys.modules, "rpc", rpc)
    sys.modules.pop("toolbar_rpc", None)
    module = load_module_from_path("toolbar_rpc", BRIDGE_DIR / "toolbar_rpc.py")
    return module, rpc, registry


def _public_functions(path: Path) -> list[ast.FunctionDef]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    return [node for node in tree.body if isinstance(node, ast.FunctionDef)]


def test_toolbar_catalog_has_every_audited_operation() -> None:
    from toolbar_catalog import AUDIT_OPERATION_COUNT, TOOLBAR_OPERATIONS

    assert AUDIT_OPERATION_COUNT == 763
    assert len(TOOLBAR_OPERATIONS) == AUDIT_OPERATION_COUNT
    assert len({entry["tool_name"] for entry in TOOLBAR_OPERATIONS}) == 763
    assert len({entry["freecad_name"] for entry in TOOLBAR_OPERATIONS}) == 763
    assert all(
        re.fullmatch(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*", entry["tool_name"])
        for entry in TOOLBAR_OPERATIONS
    )
    assert all(
        entry["freecad_name"] != entry["tool_name"] for entry in TOOLBAR_OPERATIONS
    )
    assert {entry["kind"] for entry in TOOLBAR_OPERATIONS} == {
        "command",
        "indexed_action",
        "color_widget",
    }


def test_every_toolbar_operation_has_one_tool_and_one_rpc_file() -> None:
    from toolbar_catalog import TOOLBAR_OPERATIONS

    expected = {entry["tool_name"] for entry in TOOLBAR_OPERATIONS}
    tool_names = {
        path.stem
        for path in (BRIDGE_DIR / "tools").glob("*.py")
        if path.stem in expected
    }
    rpc_names = {
        path.stem.removeprefix("rpc_")
        for path in (BRIDGE_DIR / "rpc_methods").glob("rpc_*.py")
        if path.stem.removeprefix("rpc_") in expected
    }

    assert tool_names == expected
    assert rpc_names == expected
    assert not (BRIDGE_DIR / "tools" / "run_toolbar_operation.py").exists()
    assert not (BRIDGE_DIR / "rpc_methods" / "rpc_run_toolbar_operation.py").exists()


def test_every_toolbar_tool_module_exports_one_matching_lower_snake_function() -> None:
    from toolbar_catalog import TOOLBAR_OPERATIONS

    for operation in TOOLBAR_OPERATIONS:
        tool_name = operation["tool_name"]
        path = BRIDGE_DIR / "tools" / f"{tool_name}.py"
        functions = _public_functions(path)
        assert [function.name for function in functions] == [tool_name]
        assert any(
            isinstance(decorator, ast.Call)
            and isinstance(decorator.func, ast.Attribute)
            and decorator.func.attr == "tool"
            for decorator in functions[0].decorator_list
        )
        source = ast.unparse(functions[0])
        assert f"server.{tool_name}" in source
        assert "run_toolbar_operation" not in source


def test_every_toolbar_rpc_module_exports_one_matching_lower_snake_function() -> None:
    from toolbar_catalog import TOOLBAR_OPERATIONS

    for operation in TOOLBAR_OPERATIONS:
        tool_name = operation["tool_name"]
        path = BRIDGE_DIR / "rpc_methods" / f"rpc_{tool_name}.py"
        functions = _public_functions(path)
        assert [function.name for function in functions] == [tool_name]
        assert any(
            isinstance(decorator, ast.Name) and decorator.id == "rpc_method"
            for decorator in functions[0].decorator_list
        )
        assert functions[0].args.args[0].arg == "self"


def test_toolbar_command_rpc_executes_exact_index(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = FakeCommand()
    _, _, registry = _load_toolbar_rpc(monkeypatch, command)
    load_module_from_path(
        "rpc_std_draw_style_hidden_line",
        BRIDGE_DIR / "rpc_methods" / "rpc_std_draw_style_hidden_line.py",
    )

    result = registry["std_draw_style_hidden_line"](types.SimpleNamespace(TIMEOUT=1))

    assert result["success"] is True
    assert result["tool_name"] == "std_draw_style_hidden_line"
    assert result["freecad_name"] == "Std_DrawStyleHiddenLine"
    assert result["index"] == 3
    assert command.indices == [3]


def test_toolbar_command_rejects_inactive_state(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module, _, _ = _load_toolbar_rpc(monkeypatch, FakeCommand(active=False))
    result = module._run_command_operation(
        {
            "tool_name": "part_cut",
            "freecad_name": "Part_Cut",
            "label": "Cut",
            "kind": "command",
            "command": "Part_Cut",
            "index": 0,
            "workbench_id": "PartWorkbench",
        }
    )

    assert result["success"] is False
    assert "inactive" in result["error"]


def test_toolbar_command_initializes_owning_workbench(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = FakeCommand()
    module, rpc, _ = _load_toolbar_rpc(monkeypatch)
    activated = []
    rpc.FreeCADGui.listWorkbenches = lambda: {"PartWorkbench": object()}
    rpc.FreeCADGui.activateWorkbench = lambda name: activated.append(name) or True
    rpc.FreeCADGui.Command.get = lambda _: command if activated else None
    result = module._run_command_operation(
        {
            "tool_name": "part_cut",
            "freecad_name": "Part_Cut",
            "label": "Cut",
            "kind": "command",
            "command": "Part_Cut",
            "index": 0,
            "workbench_id": "PartWorkbench",
        }
    )

    assert result["success"] is True
    assert activated == ["PartWorkbench"]


def test_partgui_injection_initializes_part_workbench(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from toolbar_catalog import TOOLBAR_OPERATION_BY_NAME, WORKBENCH_IDS

    command = FakeCommand()
    module, rpc, _ = _load_toolbar_rpc(monkeypatch)
    activated = []
    rpc.FreeCADGui.listWorkbenches = lambda: {"PartWorkbench": object()}
    rpc.FreeCADGui.activateWorkbench = lambda name: activated.append(name) or True
    rpc.FreeCADGui.Command.get = lambda _: command if activated else None
    entry = TOOLBAR_OPERATION_BY_NAME["part_select_filter"]
    result = module._run_command_operation(
        {
            **entry,
            "workbench_id": WORKBENCH_IDS[entry["workbench"]],
        }
    )

    assert result["success"] is True
    assert activated == ["PartWorkbench"]


def test_spreadsheet_color_applies_selected_ranges_transactionally(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module, rpc, _ = _load_toolbar_rpc(monkeypatch)
    calls = []
    document = types.SimpleNamespace(
        openTransaction=lambda label: calls.append(("open", label)),
        recompute=lambda: calls.append(("recompute",)),
        commitTransaction=lambda: calls.append(("commit",)),
        abortTransaction=lambda: calls.append(("abort",)),
    )
    sheet = types.SimpleNamespace(
        setForeground=lambda span, color: calls.append(("set", span, color)),
        setBackground=lambda span, color: calls.append(("set-background", span, color)),
        clearForeground=lambda span: calls.append(("clear", span)),
        clearBackground=lambda span: calls.append(("clear-background", span)),
        getDocument=lambda: document,
    )
    rpc.FreeCADGui.activeView = lambda: types.SimpleNamespace(
        getSheet=lambda: sheet,
        selectedRanges=lambda: ["A1:B2", "D4"],
        currentIndex=lambda: "A1",
    )
    result = module._run_color_operation(
        {
            "tool_name": "spreadsheet_foreground_color",
            "freecad_name": "Spreadsheet_ForegroundColor",
            "label": "Text / foreground color picker",
            "kind": "color_widget",
            "channel": "foreground",
        },
        [0.2, 0.4, 0.6],
        False,
    )

    assert result["success"] is True
    assert result["affected"] == 2
    assert ("set", "A1:B2", (0.2, 0.4, 0.6)) in calls
    assert ("set", "D4", (0.2, 0.4, 0.6)) in calls
    assert calls[-2:] == [("recompute",), ("commit",)]
