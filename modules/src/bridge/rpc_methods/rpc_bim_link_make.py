from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_link_make",
    "freecad_name": "BIM_LinkMake",
    "label": "Make Link",
    "kind": "command",
    "command": "BIM_LinkMake",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_link_make(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
