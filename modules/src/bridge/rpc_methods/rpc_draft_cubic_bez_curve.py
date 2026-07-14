from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_cubic_bez_curve",
    "freecad_name": "Draft_CubicBezCurve",
    "label": "Cubic Bézier Curve",
    "kind": "command",
    "command": "Draft_CubicBezCurve",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def draft_cubic_bez_curve(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
