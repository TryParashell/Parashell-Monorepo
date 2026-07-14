from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "std_workbench",
    "freecad_name": "Std_Workbench",
    "label": "Workbench",
    "kind": "command",
    "command": "Std_Workbench",
    "index": 0,
    "workbench_id": None,
    "conditions": (),
}


@rpc_method
def std_workbench(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
