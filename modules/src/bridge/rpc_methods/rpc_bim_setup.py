from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_setup",
    "freecad_name": "BIM_Setup",
    "label": "BIM Setup",
    "kind": "command",
    "command": "BIM_Setup",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_setup(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
