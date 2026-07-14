from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "std_undo",
    "freecad_name": "Std_Undo",
    "label": "Undo",
    "kind": "command",
    "command": "Std_Undo",
    "index": 0,
    "workbench_id": None,
    "conditions": (),
}


@rpc_method
def std_undo(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
