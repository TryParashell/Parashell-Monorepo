from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_map_sketch",
    "freecad_name": "Sketcher_MapSketch",
    "label": "Attach Sketch",
    "kind": "command",
    "command": "Sketcher_MapSketch",
    "index": 0,
    "workbench_id": "PartDesignWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_map_sketch(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
