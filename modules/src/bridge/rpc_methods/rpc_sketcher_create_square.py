from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_create_square",
    "freecad_name": "Sketcher_CreateSquare",
    "label": "Square",
    "kind": "command",
    "command": "Sketcher_CreateSquare",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_create_square(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
