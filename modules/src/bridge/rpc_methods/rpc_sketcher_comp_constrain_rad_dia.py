from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_comp_constrain_rad_dia",
    "freecad_name": "Sketcher_CompConstrainRadDia",
    "label": "Radius/Diameter Dimension",
    "kind": "command",
    "command": "Sketcher_CompConstrainRadDia",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": ("separated tools=true",),
}


@rpc_method
def sketcher_comp_constrain_rad_dia(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
