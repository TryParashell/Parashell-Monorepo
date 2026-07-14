from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_comp_b_spline_show_hide_geometry_information",
    "freecad_name": "Sketcher_CompBSplineShowHideGeometryInformation",
    "label": "Toggle B-Spline Information Layer",
    "kind": "command",
    "command": "Sketcher_CompBSplineShowHideGeometryInformation",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_comp_b_spline_show_hide_geometry_information(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
