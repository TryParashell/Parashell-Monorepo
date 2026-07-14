from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_check_geometry",
    "freecad_name": "Part_CheckGeometry",
    "label": "Check Geometry",
    "kind": "command",
    "command": "Part_CheckGeometry",
    "index": 0,
    "workbench_id": "OpenSCADWorkbench",
    "conditions": (),
}


@rpc_method
def part_check_geometry(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
