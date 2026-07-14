from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_results_purge",
    "freecad_name": "FEM_ResultsPurge",
    "label": "Purge Results",
    "kind": "command",
    "command": "FEM_ResultsPurge",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_results_purge(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
