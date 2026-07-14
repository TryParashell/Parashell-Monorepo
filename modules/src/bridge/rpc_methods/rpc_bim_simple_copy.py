from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_simple_copy",
    "freecad_name": "BIM_SimpleCopy",
    "label": "Simple Copy",
    "kind": "command",
    "command": "BIM_SimpleCopy",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_simple_copy(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
