from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_edit",
    "freecad_name": "Draft_Edit",
    "label": "Edit",
    "kind": "command",
    "command": "Draft_Edit",
    "index": 0,
    "workbench_id": "DraftWorkbench",
    "conditions": (),
}


@rpc_method
def draft_edit(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
