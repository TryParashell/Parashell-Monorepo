from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_column",
    "freecad_name": "BIM_Column",
    "label": "Column",
    "kind": "command",
    "command": "BIM_Column",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_column(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
