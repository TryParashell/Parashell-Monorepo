from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_view_section",
    "freecad_name": "Sketcher_ViewSection",
    "label": "Toggle Section View",
    "kind": "command",
    "command": "Sketcher_ViewSection",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_view_section(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
