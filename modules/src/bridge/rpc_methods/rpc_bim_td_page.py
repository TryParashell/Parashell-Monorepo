from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_td_page",
    "freecad_name": "BIM_TDPage",
    "label": "New Page",
    "kind": "command",
    "command": "BIM_TDPage",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_td_page(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
