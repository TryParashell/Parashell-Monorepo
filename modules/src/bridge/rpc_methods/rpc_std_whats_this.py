from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "std_whats_this",
    "freecad_name": "Std_WhatsThis",
    "label": "What's This?",
    "kind": "command",
    "command": "Std_WhatsThis",
    "index": 0,
    "workbench_id": None,
    "conditions": (),
}


@rpc_method
def std_whats_this(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
