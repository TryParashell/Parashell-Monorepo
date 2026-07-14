from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_extension_thread_hole_side",
    "freecad_name": "TechDraw_ExtensionThreadHoleSide",
    "label": "Cosmetic Thread Hole Side View",
    "kind": "command",
    "command": "TechDraw_ExtensionThreadHoleSide",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_extension_thread_hole_side(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
