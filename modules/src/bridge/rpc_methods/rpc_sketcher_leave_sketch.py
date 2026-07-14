from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_leave_sketch",
    "freecad_name": "Sketcher_LeaveSketch",
    "label": "Leave Sketch",
    "kind": "command",
    "command": "Sketcher_LeaveSketch",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_leave_sketch(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
