from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "std_align_to_selection",
    "freecad_name": "Std_AlignToSelection",
    "label": "Align to Selection",
    "kind": "command",
    "command": "Std_AlignToSelection",
    "index": 0,
    "workbench_id": None,
    "conditions": (),
}


@rpc_method
def std_align_to_selection(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
