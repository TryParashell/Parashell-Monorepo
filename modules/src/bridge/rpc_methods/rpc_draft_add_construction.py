from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_add_construction",
    "freecad_name": "Draft_AddConstruction",
    "label": "Add to Construction Group",
    "kind": "command",
    "command": "Draft_AddConstruction",
    "index": 0,
    "workbench_id": "DraftWorkbench",
    "conditions": (),
}


@rpc_method
def draft_add_construction(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
