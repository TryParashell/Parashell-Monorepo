from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_remove_selection_gate",
    "freecad_name": "Part_RemoveSelectionGate",
    "label": "No Selection Filters",
    "kind": "command",
    "command": "Part_RemoveSelectionGate",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_remove_selection_gate(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
