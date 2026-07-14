from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "std_link_make_relative",
    "freecad_name": "Std_LinkMakeRelative",
    "label": "Make Sub-Link",
    "kind": "command",
    "command": "Std_LinkMakeRelative",
    "index": 0,
    "workbench_id": None,
    "conditions": (),
}


@rpc_method
def std_link_make_relative(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
