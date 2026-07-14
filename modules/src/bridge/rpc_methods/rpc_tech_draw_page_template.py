from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_page_template",
    "freecad_name": "TechDraw_PageTemplate",
    "label": "New Page From Template",
    "kind": "command",
    "command": "TechDraw_PageTemplate",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_page_template(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
