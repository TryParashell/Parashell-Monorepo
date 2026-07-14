from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_camotics",
    "freecad_name": "CAM_Camotics",
    "label": "CAMotics",
    "kind": "command",
    "command": "CAM_Camotics",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": (
        "advanced OCL features enabled and detected CAMotics version is at "
        "least 1.2.2",
    ),
}


@rpc_method
def cam_camotics(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
