from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_constrain_distance",
    "freecad_name": "Sketcher_ConstrainDistance",
    "label": "Distance Dimension",
    "kind": "command",
    "command": "Sketcher_ConstrainDistance",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": ("separated tools=true",),
}


@rpc_method
def sketcher_constrain_distance(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
