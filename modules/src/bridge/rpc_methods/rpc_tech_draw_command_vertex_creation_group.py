from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_command_vertex_creation_group",
    "freecad_name": "TechDraw_CommandVertexCreationGroup",
    "label": "Cosmetic Intersection Vertices",
    "kind": "command",
    "command": "TechDraw_CommandVertexCreationGroup",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_command_vertex_creation_group(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
