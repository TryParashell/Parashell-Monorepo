from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_draft_view",
    "freecad_name": "TechDraw_DraftView",
    "label": "Draft View",
    "kind": "command",
    "command": "TechDraw_DraftView",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_draft_view(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
