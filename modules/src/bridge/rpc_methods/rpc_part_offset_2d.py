from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_offset_2d",
    "freecad_name": "Part_Offset2D",
    "label": "2D Offset",
    "kind": "command",
    "command": "Part_Offset2D",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_offset_2d(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
