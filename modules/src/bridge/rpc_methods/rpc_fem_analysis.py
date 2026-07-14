from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_analysis",
    "freecad_name": "FEM_Analysis",
    "label": "New Analysis",
    "kind": "command",
    "command": "FEM_Analysis",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_analysis(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
