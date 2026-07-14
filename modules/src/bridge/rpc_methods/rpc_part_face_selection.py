from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_face_selection",
    "freecad_name": "Part_FaceSelection",
    "label": "Face Selection",
    "kind": "command",
    "command": "Part_FaceSelection",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_face_selection(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
