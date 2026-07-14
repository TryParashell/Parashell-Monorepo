from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_make_face",
    "freecad_name": "Part_MakeFace",
    "label": "Face From Wires",
    "kind": "command",
    "command": "Part_MakeFace",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_make_face(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
