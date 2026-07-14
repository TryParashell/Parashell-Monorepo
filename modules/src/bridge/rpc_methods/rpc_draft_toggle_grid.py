from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_toggle_grid",
    "freecad_name": "Draft_ToggleGrid",
    "label": "Toggle Grid",
    "kind": "command",
    "command": "Draft_ToggleGrid",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def draft_toggle_grid(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
