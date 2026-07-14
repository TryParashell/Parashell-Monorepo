from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_extension_threads_group",
    "freecad_name": "TechDraw_ExtensionThreadsGroup",
    "label": "Cosmetic Thread Hole Side View",
    "kind": "command",
    "command": "TechDraw_ExtensionThreadsGroup",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_extension_threads_group(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
