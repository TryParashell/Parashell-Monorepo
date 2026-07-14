from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_extension_thread_bolt_side",
    "freecad_name": "TechDraw_ExtensionThreadBoltSide",
    "label": "Cosmetic Thread Bolt Side View",
    "kind": "command",
    "command": "TechDraw_ExtensionThreadBoltSide",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_extension_thread_bolt_side(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
