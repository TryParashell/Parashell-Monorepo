from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_toggle_active_constraint",
    "freecad_name": "Sketcher_ToggleActiveConstraint",
    "label": "Toggle Constraints",
    "kind": "command",
    "command": "Sketcher_ToggleActiveConstraint",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_toggle_active_constraint(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
