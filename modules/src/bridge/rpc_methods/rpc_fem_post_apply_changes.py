from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_post_apply_changes",
    "freecad_name": "FEM_PostApplyChanges",
    "label": "Apply Changes to Pipeline",
    "kind": "command",
    "command": "FEM_PostApplyChanges",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": ("FC_USE_VTK",),
}


@rpc_method
def fem_post_apply_changes(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
