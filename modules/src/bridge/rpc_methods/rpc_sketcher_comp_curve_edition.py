from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_comp_curve_edition",
    "freecad_name": "Sketcher_CompCurveEdition",
    "label": "Edit Edges",
    "kind": "command",
    "command": "Sketcher_CompCurveEdition",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_comp_curve_edition(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
