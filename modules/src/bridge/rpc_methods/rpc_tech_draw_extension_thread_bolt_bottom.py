from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_extension_thread_bolt_bottom",
    "freecad_name": "TechDraw_ExtensionThreadBoltBottom",
    "label": "Cosmetic Thread Bolt Bottom View",
    "kind": "command",
    "command": "TechDraw_ExtensionThreadBoltBottom",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_extension_thread_bolt_bottom(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
