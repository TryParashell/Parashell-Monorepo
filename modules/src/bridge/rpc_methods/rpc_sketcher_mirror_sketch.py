from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_mirror_sketch",
    "freecad_name": "Sketcher_MirrorSketch",
    "label": "Mirror Sketch",
    "kind": "command",
    "command": "Sketcher_MirrorSketch",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_mirror_sketch(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
