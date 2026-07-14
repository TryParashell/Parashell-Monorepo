from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_boolean_fragments",
    "freecad_name": "Part_BooleanFragments",
    "label": "Boolean Fragments",
    "kind": "command",
    "command": "Part_BooleanFragments",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_boolean_fragments(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
