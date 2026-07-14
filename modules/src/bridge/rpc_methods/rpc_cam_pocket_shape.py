from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_pocket_shape",
    "freecad_name": "CAM_Pocket_Shape",
    "label": "Pocket Shape",
    "kind": "command",
    "command": "CAM_Pocket_Shape",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": (),
}


@rpc_method
def cam_pocket_shape(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
