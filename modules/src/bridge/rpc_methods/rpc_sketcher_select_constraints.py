from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_select_constraints",
    "freecad_name": "Sketcher_SelectConstraints",
    "label": "Select Associated Constraints",
    "kind": "command",
    "command": "Sketcher_SelectConstraints",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_select_constraints(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
