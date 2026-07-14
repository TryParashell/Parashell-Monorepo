from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_edge_selection",
    "freecad_name": "Part_EdgeSelection",
    "label": "Edge Selection",
    "kind": "command",
    "command": "Part_EdgeSelection",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_edge_selection(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
