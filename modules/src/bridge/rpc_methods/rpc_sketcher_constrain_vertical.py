from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_constrain_vertical",
    "freecad_name": "Sketcher_ConstrainVertical",
    "label": "Vertical Constraint",
    "kind": "command",
    "command": "Sketcher_ConstrainVertical",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": ("Auto Horizontal/Vertical=false",),
}


@rpc_method
def sketcher_constrain_vertical(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
