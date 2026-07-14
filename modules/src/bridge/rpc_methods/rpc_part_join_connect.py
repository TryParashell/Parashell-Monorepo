from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_join_connect",
    "freecad_name": "Part_JoinConnect",
    "label": "Connect Shapes",
    "kind": "command",
    "command": "Part_JoinConnect",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_join_connect(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
