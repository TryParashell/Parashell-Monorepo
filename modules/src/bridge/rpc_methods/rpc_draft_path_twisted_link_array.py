from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_path_twisted_link_array",
    "freecad_name": "Draft_PathTwistedLinkArray",
    "label": "Twisted Path Link Array",
    "kind": "command",
    "command": "Draft_PathTwistedLinkArray",
    "index": 0,
    "workbench_id": "DraftWorkbench",
    "conditions": (),
}


@rpc_method
def draft_path_twisted_link_array(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
