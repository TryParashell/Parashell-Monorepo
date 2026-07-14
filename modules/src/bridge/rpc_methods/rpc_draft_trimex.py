from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_trimex",
    "freecad_name": "Draft_Trimex",
    "label": "Trimex",
    "kind": "command",
    "command": "Draft_Trimex",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def draft_trimex(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
