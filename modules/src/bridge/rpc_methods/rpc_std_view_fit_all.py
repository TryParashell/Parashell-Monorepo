from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "std_view_fit_all",
    "freecad_name": "Std_ViewFitAll",
    "label": "Fit All",
    "kind": "command",
    "command": "Std_ViewFitAll",
    "index": 0,
    "workbench_id": None,
    "conditions": (),
}


@rpc_method
def std_view_fit_all(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
