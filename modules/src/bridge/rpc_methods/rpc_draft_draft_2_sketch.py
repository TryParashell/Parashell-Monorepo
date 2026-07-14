from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_draft_2_sketch",
    "freecad_name": "Draft_Draft2Sketch",
    "label": "Draft to Sketch",
    "kind": "command",
    "command": "Draft_Draft2Sketch",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def draft_draft_2_sketch(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
