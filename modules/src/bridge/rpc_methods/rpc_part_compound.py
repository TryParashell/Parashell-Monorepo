from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_compound",
    "freecad_name": "Part_Compound",
    "label": "Compound",
    "kind": "command",
    "command": "Part_Compound",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_compound(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
