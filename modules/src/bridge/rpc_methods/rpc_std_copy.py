from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "std_copy",
    "freecad_name": "Std_Copy",
    "label": "Copy",
    "kind": "command",
    "command": "Std_Copy",
    "index": 0,
    "workbench_id": None,
    "conditions": (),
}


@rpc_method
def std_copy(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
