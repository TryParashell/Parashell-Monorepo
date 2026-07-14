from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_rotate",
    "freecad_name": "Sketcher_Rotate",
    "label": "Rotate / Polar Transform",
    "kind": "command",
    "command": "Sketcher_Rotate",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_rotate(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
