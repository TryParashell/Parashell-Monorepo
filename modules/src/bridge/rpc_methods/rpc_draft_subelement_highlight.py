from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_subelement_highlight",
    "freecad_name": "Draft_SubelementHighlight",
    "label": "Highlight Subelements",
    "kind": "command",
    "command": "Draft_SubelementHighlight",
    "index": 0,
    "workbench_id": "DraftWorkbench",
    "conditions": (),
}


@rpc_method
def draft_subelement_highlight(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
