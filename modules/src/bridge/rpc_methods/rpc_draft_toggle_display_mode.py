from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_toggle_display_mode",
    "freecad_name": "Draft_ToggleDisplayMode",
    "label": "Toggle Wireframe",
    "kind": "command",
    "command": "Draft_ToggleDisplayMode",
    "index": 0,
    "workbench_id": "DraftWorkbench",
    "conditions": (),
}


@rpc_method
def draft_toggle_display_mode(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
