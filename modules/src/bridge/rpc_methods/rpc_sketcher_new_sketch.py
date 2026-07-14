from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_new_sketch",
    "freecad_name": "Sketcher_NewSketch",
    "label": "New Sketch",
    "kind": "command",
    "command": "Sketcher_NewSketch",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": ("SketcherGui imports successfully / BUILD_SKETCHER",),
}


@rpc_method
def sketcher_new_sketch(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
