from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_extension_circle_center_lines",
    "freecad_name": "TechDraw_ExtensionCircleCenterLines",
    "label": "Circle Centerlines",
    "kind": "command",
    "command": "TechDraw_ExtensionCircleCenterLines",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_extension_circle_center_lines(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
