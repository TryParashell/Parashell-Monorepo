from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_redraw_page",
    "freecad_name": "TechDraw_RedrawPage",
    "label": "Redraw Page",
    "kind": "command",
    "command": "TechDraw_RedrawPage",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_redraw_page(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
