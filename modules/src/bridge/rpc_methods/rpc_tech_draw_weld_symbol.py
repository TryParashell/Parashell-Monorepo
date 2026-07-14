from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_weld_symbol",
    "freecad_name": "TechDraw_WeldSymbol",
    "label": "Weld Symbol",
    "kind": "command",
    "command": "TechDraw_WeldSymbol",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_weld_symbol(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
