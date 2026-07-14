from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_cylinder",
    "freecad_name": "Part_Cylinder",
    "label": "Cylinder",
    "kind": "command",
    "command": "Part_Cylinder",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_cylinder(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
