from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_clone_tools",
    "freecad_name": "BIM_CloneTools",
    "label": "Cloning Tools",
    "kind": "command",
    "command": "BIM_CloneTools",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_clone_tools(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
