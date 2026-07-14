from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_pocket_3d",
    "freecad_name": "CAM_Pocket3D",
    "label": "3D Pocket",
    "kind": "command",
    "command": "CAM_Pocket3D",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": ("advanced OCL/OpenCamLib group unavailable (default/fallback)",),
}


@rpc_method
def cam_pocket_3d(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
