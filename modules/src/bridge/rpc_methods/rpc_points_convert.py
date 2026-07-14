from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "points_convert",
    "freecad_name": "Points_Convert",
    "label": "Convert to Points",
    "kind": "command",
    "command": "Points_Convert",
    "index": 0,
    "workbench_id": "PointsWorkbench",
    "conditions": (),
}


@rpc_method
def points_convert(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
