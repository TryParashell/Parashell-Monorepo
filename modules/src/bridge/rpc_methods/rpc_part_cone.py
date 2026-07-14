from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_cone",
    "freecad_name": "Part_Cone",
    "label": "Cone",
    "kind": "command",
    "command": "Part_Cone",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_cone(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
