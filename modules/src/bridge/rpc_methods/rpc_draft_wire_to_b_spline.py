from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_wire_to_b_spline",
    "freecad_name": "Draft_WireToBSpline",
    "label": "Convert Wire/B-Spline",
    "kind": "command",
    "command": "Draft_WireToBSpline",
    "index": 0,
    "workbench_id": "DraftWorkbench",
    "conditions": (),
}


@rpc_method
def draft_wire_to_b_spline(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
