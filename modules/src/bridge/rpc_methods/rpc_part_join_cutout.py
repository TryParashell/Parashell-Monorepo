from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_join_cutout",
    "freecad_name": "Part_JoinCutout",
    "label": "Cutout Shape",
    "kind": "command",
    "command": "Part_JoinCutout",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_join_cutout(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
