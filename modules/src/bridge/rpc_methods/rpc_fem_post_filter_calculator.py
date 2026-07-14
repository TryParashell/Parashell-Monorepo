from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_post_filter_calculator",
    "freecad_name": "FEM_PostFilterCalculator",
    "label": "Calculator Filter",
    "kind": "command",
    "command": "FEM_PostFilterCalculator",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": ("FC_USE_VTK",),
}


@rpc_method
def fem_post_filter_calculator(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
