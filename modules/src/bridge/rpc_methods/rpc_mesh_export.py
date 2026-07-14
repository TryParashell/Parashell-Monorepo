from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "mesh_export",
    "freecad_name": "Mesh_Export",
    "label": "Export Mesh…",
    "kind": "command",
    "command": "Mesh_Export",
    "index": 0,
    "workbench_id": "MeshWorkbench",
    "conditions": (),
}


@rpc_method
def mesh_export(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
