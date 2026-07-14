from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_command_add_offset_vertex",
    "freecad_name": "TechDraw_CommandAddOffsetVertex",
    "label": "Offset Vertex",
    "kind": "command",
    "command": "TechDraw_CommandAddOffsetVertex",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_command_add_offset_vertex(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
