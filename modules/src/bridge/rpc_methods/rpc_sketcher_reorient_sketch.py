from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_reorient_sketch",
    "freecad_name": "Sketcher_ReorientSketch",
    "label": "Reorient Sketch",
    "kind": "command",
    "command": "Sketcher_ReorientSketch",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_reorient_sketch(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
