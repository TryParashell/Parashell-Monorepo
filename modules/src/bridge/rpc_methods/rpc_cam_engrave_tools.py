from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_engrave_tools",
    "freecad_name": "CAM_EngraveTools",
    "label": "Engraving Operations",
    "kind": "command",
    "command": "CAM_EngraveTools",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": (),
}


@rpc_method
def cam_engrave_tools(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
