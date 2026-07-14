from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_operation_copy",
    "freecad_name": "CAM_OperationCopy",
    "label": "Copy Operation",
    "kind": "command",
    "command": "CAM_OperationCopy",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": (),
}


@rpc_method
def cam_operation_copy(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
