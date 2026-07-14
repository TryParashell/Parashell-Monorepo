from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_xor",
    "freecad_name": "Part_XOR",
    "label": "Boolean XOR",
    "kind": "command",
    "command": "Part_XOR",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_xor(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
