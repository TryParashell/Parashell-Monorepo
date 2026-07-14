from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_post_filter_cut_function",
    "freecad_name": "FEM_PostFilterCutFunction",
    "label": "Function Cut Filter",
    "kind": "command",
    "command": "FEM_PostFilterCutFunction",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": ("FC_USE_VTK",),
}


@rpc_method
def fem_post_filter_cut_function(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
