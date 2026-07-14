from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_beam",
    "freecad_name": "BIM_Beam",
    "label": "Beam",
    "kind": "command",
    "command": "BIM_Beam",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_beam(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
