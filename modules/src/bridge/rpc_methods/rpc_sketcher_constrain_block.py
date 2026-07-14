from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_constrain_block",
    "freecad_name": "Sketcher_ConstrainBlock",
    "label": "Block Constraint",
    "kind": "command",
    "command": "Sketcher_ConstrainBlock",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_constrain_block(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
