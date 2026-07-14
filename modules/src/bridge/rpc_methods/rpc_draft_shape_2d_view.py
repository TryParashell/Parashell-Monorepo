from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_shape_2d_view",
    "freecad_name": "Draft_Shape2DView",
    "label": "Shape 2D View",
    "kind": "command",
    "command": "Draft_Shape2DView",
    "index": 0,
    "workbench_id": "DraftWorkbench",
    "conditions": (),
}


@rpc_method
def draft_shape_2d_view(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
