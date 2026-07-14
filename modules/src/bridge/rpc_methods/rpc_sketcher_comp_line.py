from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_comp_line",
    "freecad_name": "Sketcher_CompLine",
    "label": "Polyline",
    "kind": "command",
    "command": "Sketcher_CompLine",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": ("Unified Line Commands=true (default)",),
}


@rpc_method
def sketcher_comp_line(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
