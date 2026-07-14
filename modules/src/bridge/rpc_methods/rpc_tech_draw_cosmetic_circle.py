from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_cosmetic_circle",
    "freecad_name": "TechDraw_CosmeticCircle",
    "label": "Cosmetic 1 Point Circle",
    "kind": "command",
    "command": "TechDraw_CosmeticCircle",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_cosmetic_circle(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
