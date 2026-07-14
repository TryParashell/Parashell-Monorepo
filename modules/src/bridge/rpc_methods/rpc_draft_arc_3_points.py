from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_arc_3_points",
    "freecad_name": "Draft_Arc_3Points",
    "label": "Arc From 3 Points",
    "kind": "command",
    "command": "Draft_Arc_3Points",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def draft_arc_3_points(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
