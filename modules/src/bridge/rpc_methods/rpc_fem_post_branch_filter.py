from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_post_branch_filter",
    "freecad_name": "FEM_PostBranchFilter",
    "label": "Pipeline Branch",
    "kind": "command",
    "command": "FEM_PostBranchFilter",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": ("FC_USE_VTK",),
}


@rpc_method
def fem_post_branch_filter(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
