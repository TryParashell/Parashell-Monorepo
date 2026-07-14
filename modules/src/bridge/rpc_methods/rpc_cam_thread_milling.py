from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_thread_milling",
    "freecad_name": "CAM_ThreadMilling",
    "label": "Thread Milling",
    "kind": "command",
    "command": "CAM_ThreadMilling",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": (),
}


@rpc_method
def cam_thread_milling(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
