from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_projection",
    "freecad_name": "Sketcher_Projection",
    "label": "External Projection",
    "kind": "command",
    "command": "Sketcher_Projection",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_projection(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
