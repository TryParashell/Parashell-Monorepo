from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "std_view_fit_selection",
    "freecad_name": "Std_ViewFitSelection",
    "label": "Fit Selection",
    "kind": "command",
    "command": "Std_ViewFitSelection",
    "index": 0,
    "workbench_id": None,
    "conditions": (),
}


@rpc_method
def std_view_fit_selection(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
