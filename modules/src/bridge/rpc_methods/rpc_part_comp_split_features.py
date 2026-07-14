from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_comp_split_features",
    "freecad_name": "Part_CompSplitFeatures",
    "label": "Split Shapes",
    "kind": "command",
    "command": "Part_CompSplitFeatures",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_comp_split_features(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
