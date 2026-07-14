from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_constrain_distance_y",
    "freecad_name": "Sketcher_ConstrainDistanceY",
    "label": "Vertical Dimension",
    "kind": "command",
    "command": "Sketcher_ConstrainDistanceY",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": ("separated tools=true",),
}


@rpc_method
def sketcher_constrain_distance_y(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
