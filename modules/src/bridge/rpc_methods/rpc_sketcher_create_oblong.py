from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_create_oblong",
    "freecad_name": "Sketcher_CreateOblong",
    "label": "Rounded Rectangle",
    "kind": "command",
    "command": "Sketcher_CreateOblong",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_create_oblong(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
