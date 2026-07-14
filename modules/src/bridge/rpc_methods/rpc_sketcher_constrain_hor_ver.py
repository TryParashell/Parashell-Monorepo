from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_constrain_hor_ver",
    "freecad_name": "Sketcher_ConstrainHorVer",
    "label": "Horizontal/Vertical Constraint",
    "kind": "command",
    "command": "Sketcher_ConstrainHorVer",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_constrain_hor_ver(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
