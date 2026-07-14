from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_datums",
    "freecad_name": "Part_Datums",
    "label": "Datums",
    "kind": "command",
    "command": "Part_Datums",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_datums(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
