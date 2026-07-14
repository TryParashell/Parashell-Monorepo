from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "points_poly_cut",
    "freecad_name": "Points_PolyCut",
    "label": "Cut Point Cloud",
    "kind": "command",
    "command": "Points_PolyCut",
    "index": 0,
    "workbench_id": "PointsWorkbench",
    "conditions": (),
}


@rpc_method
def points_poly_cut(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
