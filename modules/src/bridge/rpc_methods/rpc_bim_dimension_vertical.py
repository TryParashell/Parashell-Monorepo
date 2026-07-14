from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_dimension_vertical",
    "freecad_name": "BIM_DimensionVertical",
    "label": "Vertical Dimension",
    "kind": "command",
    "command": "BIM_DimensionVertical",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_dimension_vertical(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
