from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_cut",
    "freecad_name": "Part_Cut",
    "label": "Cut",
    "kind": "command",
    "command": "Part_Cut",
    "index": 0,
    "workbench_id": "OpenSCADWorkbench",
    "conditions": (),
}


@rpc_method
def part_cut(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
