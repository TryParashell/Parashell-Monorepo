from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_facebinder",
    "freecad_name": "Draft_Facebinder",
    "label": "Facebinder",
    "kind": "command",
    "command": "Draft_Facebinder",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def draft_facebinder(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
