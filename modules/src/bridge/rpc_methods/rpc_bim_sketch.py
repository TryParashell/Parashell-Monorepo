from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_sketch",
    "freecad_name": "BIM_Sketch",
    "label": "New Sketch",
    "kind": "command",
    "command": "BIM_Sketch",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_sketch(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
