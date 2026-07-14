from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_spline_tools",
    "freecad_name": "BIM_SplineTools",
    "label": "Spline Tools",
    "kind": "command",
    "command": "BIM_SplineTools",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_spline_tools(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
