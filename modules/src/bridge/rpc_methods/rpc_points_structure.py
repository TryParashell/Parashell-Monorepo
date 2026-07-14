from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "points_structure",
    "freecad_name": "Points_Structure",
    "label": "Structured Point Cloud",
    "kind": "command",
    "command": "Points_Structure",
    "index": 0,
    "workbench_id": "PointsWorkbench",
    "conditions": (),
}


@rpc_method
def points_structure(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
