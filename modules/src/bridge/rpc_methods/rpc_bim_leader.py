from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_leader",
    "freecad_name": "BIM_Leader",
    "label": "Leader",
    "kind": "command",
    "command": "BIM_Leader",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_leader(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
