from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_comp_create_rectangles",
    "freecad_name": "Sketcher_CompCreateRectangles",
    "label": "Rectangle",
    "kind": "command",
    "command": "Sketcher_CompCreateRectangles",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_comp_create_rectangles(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
