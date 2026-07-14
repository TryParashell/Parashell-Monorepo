from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_constrain_radiam",
    "freecad_name": "Sketcher_ConstrainRadiam",
    "label": "Radius/Diameter Dimension",
    "kind": "command",
    "command": "Sketcher_ConstrainRadiam",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_constrain_radiam(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
