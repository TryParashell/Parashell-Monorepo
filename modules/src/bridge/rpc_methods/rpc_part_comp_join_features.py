from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_comp_join_features",
    "freecad_name": "Part_CompJoinFeatures",
    "label": "Join Shapes",
    "kind": "command",
    "command": "Part_CompJoinFeatures",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_comp_join_features(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
