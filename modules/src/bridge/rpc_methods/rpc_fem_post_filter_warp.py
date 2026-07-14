from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_post_filter_warp",
    "freecad_name": "FEM_PostFilterWarp",
    "label": "Warp Filter",
    "kind": "command",
    "command": "FEM_PostFilterWarp",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": ("FC_USE_VTK",),
}


@rpc_method
def fem_post_filter_warp(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
