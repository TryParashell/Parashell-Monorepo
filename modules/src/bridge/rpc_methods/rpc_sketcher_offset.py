from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_offset",
    "freecad_name": "Sketcher_Offset",
    "label": "Offset",
    "kind": "command",
    "command": "Sketcher_Offset",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_offset(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
