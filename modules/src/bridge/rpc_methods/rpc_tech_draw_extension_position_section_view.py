from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_extension_position_section_view",
    "freecad_name": "TechDraw_ExtensionPositionSectionView",
    "label": "Position Section View",
    "kind": "command",
    "command": "TechDraw_ExtensionPositionSectionView",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_extension_position_section_view(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
