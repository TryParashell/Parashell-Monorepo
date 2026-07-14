from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_explode_compound",
    "freecad_name": "Part_ExplodeCompound",
    "label": "Explode Compound",
    "kind": "command",
    "command": "Part_ExplodeCompound",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_explode_compound(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
