from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_clone",
    "freecad_name": "Draft_Clone",
    "label": "Clone",
    "kind": "command",
    "command": "Draft_Clone",
    "index": 0,
    "workbench_id": "DraftWorkbench",
    "conditions": (),
}


@rpc_method
def draft_clone(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
