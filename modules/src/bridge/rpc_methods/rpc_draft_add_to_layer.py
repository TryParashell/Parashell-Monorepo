from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_add_to_layer",
    "freecad_name": "Draft_AddToLayer",
    "label": "Add to Layer",
    "kind": "command",
    "command": "Draft_AddToLayer",
    "index": 0,
    "workbench_id": "DraftWorkbench",
    "conditions": (),
}


@rpc_method
def draft_add_to_layer(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
