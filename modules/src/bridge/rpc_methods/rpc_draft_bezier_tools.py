from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_bezier_tools",
    "freecad_name": "Draft_BezierTools",
    "label": "Bézier Tools",
    "kind": "command",
    "command": "Draft_BezierTools",
    "index": 0,
    "workbench_id": "DraftWorkbench",
    "conditions": (),
}


@rpc_method
def draft_bezier_tools(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
