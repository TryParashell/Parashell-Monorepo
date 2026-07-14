from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_td_view",
    "freecad_name": "BIM_TDView",
    "label": "New View",
    "kind": "command",
    "command": "BIM_TDView",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_td_view(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
