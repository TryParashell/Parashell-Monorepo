from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_trimming",
    "freecad_name": "Sketcher_Trimming",
    "label": "Trim Edge",
    "kind": "command",
    "command": "Sketcher_Trimming",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_trimming(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
