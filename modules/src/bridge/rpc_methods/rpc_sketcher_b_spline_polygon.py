from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_b_spline_polygon",
    "freecad_name": "Sketcher_BSplinePolygon",
    "label": "Toggle B-Spline Control Polygon",
    "kind": "command",
    "command": "Sketcher_BSplinePolygon",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_b_spline_polygon(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
