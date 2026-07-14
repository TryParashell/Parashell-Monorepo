from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "mesh_split_components",
    "freecad_name": "Mesh_SplitComponents",
    "label": "Split by Components",
    "kind": "command",
    "command": "Mesh_SplitComponents",
    "index": 0,
    "workbench_id": "MeshWorkbench",
    "conditions": (),
}


@rpc_method
def mesh_split_components(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
