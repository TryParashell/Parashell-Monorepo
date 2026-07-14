from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_toggle_construction",
    "freecad_name": "Sketcher_ToggleConstruction",
    "label": "Toggle Construction Geometry",
    "kind": "command",
    "command": "Sketcher_ToggleConstruction",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_toggle_construction(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
