from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "open_scad_add_open_scad_element",
    "freecad_name": "OpenSCAD_AddOpenSCADElement",
    "label": "Add OpenSCAD Element",
    "kind": "command",
    "command": "OpenSCAD_AddOpenSCADElement",
    "index": 0,
    "workbench_id": "OpenSCADWorkbench",
    "conditions": ("OpenSCAD executable found",),
}


@rpc_method
def open_scad_add_open_scad_element(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
