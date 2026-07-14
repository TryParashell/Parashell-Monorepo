from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_slab",
    "freecad_name": "BIM_Slab",
    "label": "Slab",
    "kind": "command",
    "command": "BIM_Slab",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_slab(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
