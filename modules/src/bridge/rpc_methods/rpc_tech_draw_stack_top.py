from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_stack_top",
    "freecad_name": "TechDraw_StackTop",
    "label": "Stack Top",
    "kind": "command",
    "command": "TechDraw_StackTop",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_stack_top(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
