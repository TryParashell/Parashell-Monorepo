from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_view_sketch",
    "freecad_name": "Sketcher_ViewSketch",
    "label": "Align View to Sketch",
    "kind": "command",
    "command": "Sketcher_ViewSketch",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_view_sketch(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
