from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "open_scad_hull",
    "freecad_name": "OpenSCAD_Hull",
    "label": "Hull",
    "kind": "command",
    "command": "OpenSCAD_Hull",
    "index": 0,
    "workbench_id": "OpenSCADWorkbench",
    "conditions": ("OpenSCAD executable found",),
}


@rpc_method
def open_scad_hull(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
