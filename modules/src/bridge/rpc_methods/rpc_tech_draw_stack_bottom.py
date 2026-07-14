from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_stack_bottom",
    "freecad_name": "TechDraw_StackBottom",
    "label": "Stack Bottom",
    "kind": "command",
    "command": "TechDraw_StackBottom",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_stack_bottom(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
