from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "mesh_fill_interactive_hole",
    "freecad_name": "Mesh_FillInteractiveHole",
    "label": "Close Hole",
    "kind": "command",
    "command": "Mesh_FillInteractiveHole",
    "index": 0,
    "workbench_id": "MeshWorkbench",
    "conditions": (),
}


@rpc_method
def mesh_fill_interactive_hole(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
