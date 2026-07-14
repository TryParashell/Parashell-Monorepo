from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_compound",
    "freecad_name": "BIM_Compound",
    "label": "Compound",
    "kind": "command",
    "command": "BIM_Compound",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_compound(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
