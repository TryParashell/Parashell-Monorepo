from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "mesh_section_by_plane",
    "freecad_name": "Mesh_SectionByPlane",
    "label": "Section From Plane",
    "kind": "command",
    "command": "Mesh_SectionByPlane",
    "index": 0,
    "workbench_id": "MeshWorkbench",
    "conditions": (),
}


@rpc_method
def mesh_section_by_plane(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
