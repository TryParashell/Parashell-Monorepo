from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_copy",
    "freecad_name": "BIM_Copy",
    "label": "Copy",
    "kind": "command",
    "command": "BIM_Copy",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_copy(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
