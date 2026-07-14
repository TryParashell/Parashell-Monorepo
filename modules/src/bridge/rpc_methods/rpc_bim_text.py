from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_text",
    "freecad_name": "BIM_Text",
    "label": "Text",
    "kind": "command",
    "command": "BIM_Text",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_text(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
