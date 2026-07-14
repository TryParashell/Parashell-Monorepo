from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_add_named_group",
    "freecad_name": "Draft_AddNamedGroup",
    "label": "New Named Group",
    "kind": "command",
    "command": "Draft_AddNamedGroup",
    "index": 0,
    "workbench_id": "DraftWorkbench",
    "conditions": (),
}


@rpc_method
def draft_add_named_group(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
