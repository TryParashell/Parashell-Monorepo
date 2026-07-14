from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_symmetry",
    "freecad_name": "Sketcher_Symmetry",
    "label": "Mirror",
    "kind": "command",
    "command": "Sketcher_Symmetry",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_symmetry(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
