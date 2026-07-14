from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_shape_string",
    "freecad_name": "Draft_ShapeString",
    "label": "Shape From Text",
    "kind": "command",
    "command": "Draft_ShapeString",
    "index": 0,
    "workbench_id": "DraftWorkbench",
    "conditions": (),
}


@rpc_method
def draft_shape_string(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
