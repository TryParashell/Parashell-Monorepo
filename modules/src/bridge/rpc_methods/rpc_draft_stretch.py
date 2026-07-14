from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_stretch",
    "freecad_name": "Draft_Stretch",
    "label": "Stretch",
    "kind": "command",
    "command": "Draft_Stretch",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def draft_stretch(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
