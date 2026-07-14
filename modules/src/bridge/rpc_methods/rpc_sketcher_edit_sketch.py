from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_edit_sketch",
    "freecad_name": "Sketcher_EditSketch",
    "label": "Edit Sketch",
    "kind": "command",
    "command": "Sketcher_EditSketch",
    "index": 0,
    "workbench_id": "PartDesignWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_edit_sketch(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
