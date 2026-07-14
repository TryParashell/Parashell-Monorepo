from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_layer_manager",
    "freecad_name": "Draft_LayerManager",
    "label": "Manage Layers",
    "kind": "command",
    "command": "Draft_LayerManager",
    "index": 0,
    "workbench_id": "DraftWorkbench",
    "conditions": (),
}


@rpc_method
def draft_layer_manager(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
