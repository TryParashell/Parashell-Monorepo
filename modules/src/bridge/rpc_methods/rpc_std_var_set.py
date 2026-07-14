from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "std_var_set",
    "freecad_name": "Std_VarSet",
    "label": "Variable Set",
    "kind": "command",
    "command": "Std_VarSet",
    "index": 0,
    "workbench_id": None,
    "conditions": (),
}


@rpc_method
def std_var_set(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
