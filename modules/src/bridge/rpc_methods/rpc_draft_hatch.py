from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_hatch",
    "freecad_name": "Draft_Hatch",
    "label": "Hatch",
    "kind": "command",
    "command": "Draft_Hatch",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def draft_hatch(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
