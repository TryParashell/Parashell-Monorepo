from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_merge_sketches",
    "freecad_name": "Sketcher_MergeSketches",
    "label": "Merge Sketches",
    "kind": "command",
    "command": "Sketcher_MergeSketches",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_merge_sketches(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
