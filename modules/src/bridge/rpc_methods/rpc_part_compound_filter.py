from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_compound_filter",
    "freecad_name": "Part_CompoundFilter",
    "label": "Compound Filter",
    "kind": "command",
    "command": "Part_CompoundFilter",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_compound_filter(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
