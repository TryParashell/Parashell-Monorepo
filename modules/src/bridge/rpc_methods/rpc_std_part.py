from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "std_part",
    "freecad_name": "Std_Part",
    "label": "New Part",
    "kind": "command",
    "command": "Std_Part",
    "index": 0,
    "workbench_id": None,
    "conditions": (),
}


@rpc_method
def std_part(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
