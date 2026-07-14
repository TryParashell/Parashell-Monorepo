from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_tool_bit_dock",
    "freecad_name": "CAM_ToolBitDock",
    "label": "Add Toolbit…",
    "kind": "command",
    "command": "CAM_ToolBitDock",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": (),
}


@rpc_method
def cam_tool_bit_dock(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
