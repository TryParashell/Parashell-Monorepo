from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "open_scad_remove_subtree",
    "freecad_name": "OpenSCAD_RemoveSubtree",
    "label": "Remove Objects and Children",
    "kind": "command",
    "command": "OpenSCAD_RemoveSubtree",
    "index": 0,
    "workbench_id": "OpenSCADWorkbench",
    "conditions": (),
}


@rpc_method
def open_scad_remove_subtree(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
