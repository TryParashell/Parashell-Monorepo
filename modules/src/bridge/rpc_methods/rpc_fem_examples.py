from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_examples",
    "freecad_name": "FEM_Examples",
    "label": "FEM Examples",
    "kind": "command",
    "command": "FEM_Examples",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_examples(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
