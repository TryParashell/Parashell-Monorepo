from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_slice_apart",
    "freecad_name": "Part_SliceApart",
    "label": "Slice Apart",
    "kind": "command",
    "command": "Part_SliceApart",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_slice_apart(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
