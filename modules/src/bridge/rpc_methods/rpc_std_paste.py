from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "std_paste",
    "freecad_name": "Std_Paste",
    "label": "Paste",
    "kind": "command",
    "command": "Std_Paste",
    "index": 0,
    "workbench_id": None,
    "conditions": (),
}


@rpc_method
def std_paste(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
