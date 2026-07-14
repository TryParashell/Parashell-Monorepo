from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "std_link_replace",
    "freecad_name": "Std_LinkReplace",
    "label": "Replace With Link",
    "kind": "command",
    "command": "Std_LinkReplace",
    "index": 0,
    "workbench_id": None,
    "conditions": (),
}


@rpc_method
def std_link_replace(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
