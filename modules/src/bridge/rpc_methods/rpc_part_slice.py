from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_slice",
    "freecad_name": "Part_Slice",
    "label": "Slice to Compound",
    "kind": "command",
    "command": "Part_Slice",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_slice(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
