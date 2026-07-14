from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_slope",
    "freecad_name": "Draft_Slope",
    "label": "Set Slope",
    "kind": "command",
    "command": "Draft_Slope",
    "index": 0,
    "workbench_id": "DraftWorkbench",
    "conditions": (),
}


@rpc_method
def draft_slope(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
