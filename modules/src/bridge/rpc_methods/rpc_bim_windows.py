from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_windows",
    "freecad_name": "BIM_Windows",
    "label": "Manage Doors and Windows",
    "kind": "command",
    "command": "BIM_Windows",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_windows(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
