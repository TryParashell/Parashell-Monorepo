from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "open_scad_explode_group",
    "freecad_name": "OpenSCAD_ExplodeGroup",
    "label": "Explode Group",
    "kind": "command",
    "command": "OpenSCAD_ExplodeGroup",
    "index": 0,
    "workbench_id": "OpenSCADWorkbench",
    "conditions": (),
}


@rpc_method
def open_scad_explode_group(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
