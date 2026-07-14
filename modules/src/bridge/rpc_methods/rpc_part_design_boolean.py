from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_design_boolean",
    "freecad_name": "PartDesign_Boolean",
    "label": "Boolean Operation",
    "kind": "command",
    "command": "PartDesign_Boolean",
    "index": 0,
    "workbench_id": "PartDesignWorkbench",
    "conditions": (),
}


@rpc_method
def part_design_boolean(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
