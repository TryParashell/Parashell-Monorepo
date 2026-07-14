from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_dimension_horizontal",
    "freecad_name": "BIM_DimensionHorizontal",
    "label": "Horizontal Dimension",
    "kind": "command",
    "command": "BIM_DimensionHorizontal",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_dimension_horizontal(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
