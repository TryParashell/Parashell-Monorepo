from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_extension_circle_center_lines_group",
    "freecad_name": "TechDraw_ExtensionCircleCenterLinesGroup",
    "label": "Circle Centerlines",
    "kind": "command",
    "command": "TechDraw_ExtensionCircleCenterLinesGroup",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_extension_circle_center_lines_group(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
