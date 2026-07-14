from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_comp_hor_ver",
    "freecad_name": "Sketcher_CompHorVer",
    "label": "Horizontal/Vertical Constraint",
    "kind": "command",
    "command": "Sketcher_CompHorVer",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": ("Auto Horizontal/Vertical=true (default)",),
}


@rpc_method
def sketcher_comp_hor_ver(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
