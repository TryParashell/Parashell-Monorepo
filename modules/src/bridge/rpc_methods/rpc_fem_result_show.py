from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_result_show",
    "freecad_name": "FEM_ResultShow",
    "label": "Show Result",
    "kind": "command",
    "command": "FEM_ResultShow",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_result_show(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
