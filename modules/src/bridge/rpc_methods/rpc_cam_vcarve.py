from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_vcarve",
    "freecad_name": "CAM_Vcarve",
    "label": "Vcarve",
    "kind": "command",
    "command": "CAM_Vcarve",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": (),
}


@rpc_method
def cam_vcarve(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
