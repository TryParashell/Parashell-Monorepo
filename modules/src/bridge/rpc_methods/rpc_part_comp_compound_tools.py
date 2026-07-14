from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_comp_compound_tools",
    "freecad_name": "Part_CompCompoundTools",
    "label": "Compound Tools",
    "kind": "command",
    "command": "Part_CompCompoundTools",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_comp_compound_tools(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
