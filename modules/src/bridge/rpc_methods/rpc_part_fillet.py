from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_fillet",
    "freecad_name": "Part_Fillet",
    "label": "Fillet",
    "kind": "command",
    "command": "Part_Fillet",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_fillet(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
