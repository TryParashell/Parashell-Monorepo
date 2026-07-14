from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_length_dimension",
    "freecad_name": "TechDraw_LengthDimension",
    "label": "Length Dimension",
    "kind": "command",
    "command": "TechDraw_LengthDimension",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": ("SeparatedDimensioningTools=true",),
}


@rpc_method
def tech_draw_length_dimension(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
