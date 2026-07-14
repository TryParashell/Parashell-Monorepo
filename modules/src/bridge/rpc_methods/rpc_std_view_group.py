from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "std_view_group",
    "freecad_name": "Std_ViewGroup",
    "label": "Standard Views",
    "kind": "command",
    "command": "Std_ViewGroup",
    "index": 0,
    "workbench_id": None,
    "conditions": (),
}


@rpc_method
def std_view_group(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
