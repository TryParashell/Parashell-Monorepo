from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_create_hexagon",
    "freecad_name": "Sketcher_CreateHexagon",
    "label": "Hexagon",
    "kind": "command",
    "command": "Sketcher_CreateHexagon",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_create_hexagon(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
