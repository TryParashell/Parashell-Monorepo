from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "points_merge",
    "freecad_name": "Points_Merge",
    "label": "Merge Point Clouds",
    "kind": "command",
    "command": "Points_Merge",
    "index": 0,
    "workbench_id": "PointsWorkbench",
    "conditions": (),
}


@rpc_method
def points_merge(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
