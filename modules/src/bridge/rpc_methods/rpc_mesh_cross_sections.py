from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "mesh_cross_sections",
    "freecad_name": "Mesh_CrossSections",
    "label": "Cross-Sections",
    "kind": "command",
    "command": "Mesh_CrossSections",
    "index": 0,
    "workbench_id": "MeshWorkbench",
    "conditions": (),
}


@rpc_method
def mesh_cross_sections(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
