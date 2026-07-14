from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_post_create_functions",
    "freecad_name": "FEM_PostCreateFunctions",
    "label": "Filter Functions",
    "kind": "command",
    "command": "FEM_PostCreateFunctions",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": ("FC_USE_VTK",),
}


@rpc_method
def fem_post_create_functions(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
