from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "reen_approx_surface",
    "freecad_name": "Reen_ApproxSurface",
    "label": "Approximate B-Spline Surface…",
    "kind": "command",
    "command": "Reen_ApproxSurface",
    "index": 0,
    "workbench_id": "ReverseEngineeringWorkbench",
    "conditions": (),
}


@rpc_method
def reen_approx_surface(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
