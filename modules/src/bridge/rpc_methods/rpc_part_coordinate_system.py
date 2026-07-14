from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_coordinate_system",
    "freecad_name": "Part_CoordinateSystem",
    "label": "Coordinate System",
    "kind": "command",
    "command": "Part_CoordinateSystem",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_coordinate_system(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
