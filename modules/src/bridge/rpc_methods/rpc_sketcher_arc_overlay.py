from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_arc_overlay",
    "freecad_name": "Sketcher_ArcOverlay",
    "label": "Toggle Circular Helper for Arcs",
    "kind": "command",
    "command": "Sketcher_ArcOverlay",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_arc_overlay(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
