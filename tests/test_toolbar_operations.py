from __future__ import annotations

import sys
import types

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


def _load_rpc_module(monkeypatch: pytest.MonkeyPatch, command=None):
    registry = {}
    rpc = types.ModuleType("rpc")
    rpc.__all__ = [
        "Any",
        "FreeCAD",
        "FreeCADGui",
        "_list_to_color",
        "rpc_method",
        "rpc_request_queue",
        "rpc_response_queue",
    ]
    rpc.Any = object
    rpc.FreeCAD = types.SimpleNamespace(
        Console=types.SimpleNamespace(PrintError=lambda *_: None)
    )
    command_api = types.SimpleNamespace(
        get=lambda _: command,
        update=lambda: None,
    )
    rpc.FreeCADGui = types.SimpleNamespace(
        Command=command_api,
        activeView=lambda: None,
        listWorkbenches=lambda: {},
        activateWorkbench=lambda _: False,
    )
    rpc._list_to_color = lambda value: tuple(float(channel) for channel in value)
    rpc.rpc_method = lambda function: registry.setdefault(function.__name__, function)
    rpc.rpc_request_queue = ImmediateQueue()
    rpc.rpc_response_queue = rpc.rpc_request_queue
    monkeypatch.setitem(sys.modules, "rpc", rpc)
    module = load_module_from_path(
        "rpc_run_toolbar_operation",
        BRIDGE_DIR / "rpc_methods" / "rpc_run_toolbar_operation.py",
    )
    return module, rpc


def test_toolbar_catalog_has_every_audited_operation() -> None:
    from toolbar_catalog import AUDIT_OPERATION_COUNT, TOOLBAR_OPERATIONS

    assert AUDIT_OPERATION_COUNT == 763
    assert len(TOOLBAR_OPERATIONS) == AUDIT_OPERATION_COUNT
    assert len({entry["tool_name"] for entry in TOOLBAR_OPERATIONS}) == 763
    assert {entry["kind"] for entry in TOOLBAR_OPERATIONS} == {
        "command",
        "indexed_action",
        "color_widget",
    }


def test_every_toolbar_operation_has_its_own_tool_module() -> None:
    from toolbar_catalog import TOOLBAR_OPERATIONS

    expected = {entry["tool_name"] for entry in TOOLBAR_OPERATIONS}
    actual = {
        path.stem
        for path in (BRIDGE_DIR / "tools").glob("*.py")
        if path.stem in expected
    }

    assert actual == expected
    assert not (BRIDGE_DIR / "tools" / "run_toolbar_operation.py").exists()


@pytest.mark.parametrize(
    "tool_name",
    [
        "Std_New",
        "Std_DrawStyleHiddenLine",
        "Part_SelectFilter",
        "FEM_PostCreateFunctions_Box",
        "Spreadsheet_ForegroundColor",
        "Spreadsheet_BackgroundColor",
    ],
)
def test_toolbar_tool_module_declares_one_matching_public_function(
    tool_name: str,
) -> None:
    import ast

    path = BRIDGE_DIR / "tools" / f"{tool_name}.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)]

    assert [function.name for function in functions] == [tool_name]
    assert any(
        isinstance(decorator, ast.Call)
        and isinstance(decorator.func, ast.Attribute)
        and decorator.func.attr == "tool"
        for decorator in functions[0].decorator_list
    )


def test_toolbar_command_executes_exact_index(monkeypatch: pytest.MonkeyPatch) -> None:
    command = FakeCommand()
    module, _ = _load_rpc_module(monkeypatch, command)
    result = module._run_command_operation(
        {
            "tool_name": "Std_DrawStyleHiddenLine",
            "label": "Hidden Line",
            "kind": "indexed_action",
            "command": "Std_DrawStyle",
            "index": 3,
            "workbench": "Shared standard toolbars",
        }
    )

    assert result["success"] is True
    assert result["index"] == 3
    assert command.indices == [3]


def test_toolbar_command_rejects_inactive_state(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module, _ = _load_rpc_module(monkeypatch, FakeCommand(active=False))
    result = module._run_command_operation(
        {
            "tool_name": "Part_Cut",
            "label": "Cut",
            "kind": "command",
            "command": "Part_Cut",
            "index": 0,
            "workbench": "Part workbench",
        }
    )

    assert result["success"] is False
    assert "inactive" in result["error"]


def test_toolbar_command_initializes_owning_workbench(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = FakeCommand()
    module, rpc = _load_rpc_module(monkeypatch)
    activated = []
    rpc.FreeCADGui.listWorkbenches = lambda: {"PartWorkbench": object()}
    rpc.FreeCADGui.activateWorkbench = lambda name: activated.append(name) or True
    rpc.FreeCADGui.Command.get = lambda _: command if activated else None
    result = module._run_command_operation(
        {
            "tool_name": "Part_Cut",
            "label": "Cut",
            "kind": "command",
            "command": "Part_Cut",
            "index": 0,
            "workbench": "Part workbench",
        }
    )

    assert result["success"] is True
    assert activated == ["PartWorkbench"]


def test_partgui_injection_initializes_part_workbench(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = FakeCommand()
    module, rpc = _load_rpc_module(monkeypatch)
    activated = []
    rpc.FreeCADGui.listWorkbenches = lambda: {"PartWorkbench": object()}
    rpc.FreeCADGui.activateWorkbench = lambda name: activated.append(name) or True
    rpc.FreeCADGui.Command.get = lambda _: command if activated else None
    result = module._run_command_operation(
        {
            "tool_name": "Part_SelectFilter",
            "label": "Selection filter",
            "kind": "command",
            "command": "Part_SelectFilter",
            "index": 0,
            "workbench": "PartGui global injections into shared toolbars",
        }
    )

    assert result["success"] is True
    assert activated == ["PartWorkbench"]


def test_spreadsheet_color_applies_selected_ranges_transactionally(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module, rpc = _load_rpc_module(monkeypatch)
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
            "tool_name": "Spreadsheet_ForegroundColor",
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


def test_toolbar_rpc_rejects_unknown_name_without_queueing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module, rpc = _load_rpc_module(monkeypatch)
    result = module.run_toolbar_operation(
        types.SimpleNamespace(TIMEOUT=1), "Not_A_Real_Tool"
    )

    assert result["success"] is False
    assert "Unknown toolbar operation" in result["error"]
    assert rpc.rpc_request_queue.value is None
