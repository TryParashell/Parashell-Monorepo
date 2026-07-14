from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_split",
    "freecad_name": "Draft_Split",
    "label": "Split",
    "kind": "command",
    "command": "Draft_Split",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def draft_split(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
