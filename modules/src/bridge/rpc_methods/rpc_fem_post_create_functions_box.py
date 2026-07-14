from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_post_create_functions_box",
    "freecad_name": "FEM_PostCreateFunctions_Box",
    "label": "Box",
    "kind": "indexed_action",
    "command": "FEM_PostCreateFunctions",
    "index": 3,
    "workbench_id": "FemWorkbench",
    "conditions": ("FC_USE_VTK",),
}


@rpc_method
def fem_post_create_functions_box(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
