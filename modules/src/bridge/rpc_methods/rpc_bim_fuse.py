from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_fuse",
    "freecad_name": "BIM_Fuse",
    "label": "Union",
    "kind": "command",
    "command": "BIM_Fuse",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_fuse(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
