from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_inspect",
    "freecad_name": "CAM_Inspect",
    "label": "Inspect Toolpath",
    "kind": "command",
    "command": "CAM_Inspect",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": (),
}


@rpc_method
def cam_inspect(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
