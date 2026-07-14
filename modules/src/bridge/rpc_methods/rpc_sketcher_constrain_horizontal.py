from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_constrain_horizontal",
    "freecad_name": "Sketcher_ConstrainHorizontal",
    "label": "Horizontal Constraint",
    "kind": "command",
    "command": "Sketcher_ConstrainHorizontal",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": ("Auto Horizontal/Vertical=false",),
}


@rpc_method
def sketcher_constrain_horizontal(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
