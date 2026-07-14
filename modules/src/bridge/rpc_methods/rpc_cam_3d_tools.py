from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_3d_tools",
    "freecad_name": "CAM_3dTools",
    "label": "3D Operations",
    "kind": "command",
    "command": "CAM_3dTools",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": ("advanced OCL enabled and OpenCamLib imports successfully",),
}


@rpc_method
def cam_3d_tools(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
