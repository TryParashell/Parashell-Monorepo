from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_drilling",
    "freecad_name": "CAM_Drilling",
    "label": "Drilling",
    "kind": "command",
    "command": "CAM_Drilling",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": (),
}


@rpc_method
def cam_drilling(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
