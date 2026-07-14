from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_extension_create_oblique_coord_dimension",
    "freecad_name": "TechDraw_ExtensionCreateObliqueCoordDimension",
    "label": "Oblique Coordinate Dimension",
    "kind": "command",
    "command": "TechDraw_ExtensionCreateObliqueCoordDimension",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_extension_create_oblique_coord_dimension(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
