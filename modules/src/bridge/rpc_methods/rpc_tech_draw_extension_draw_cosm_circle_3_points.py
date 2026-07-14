from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_extension_draw_cosm_circle_3_points",
    "freecad_name": "TechDraw_ExtensionDrawCosmCircle3Points",
    "label": "Cosmetic 3 Point Circle",
    "kind": "command",
    "command": "TechDraw_ExtensionDrawCosmCircle3Points",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_extension_draw_cosm_circle_3_points(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
