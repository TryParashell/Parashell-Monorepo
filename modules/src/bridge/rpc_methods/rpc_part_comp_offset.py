from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_comp_offset",
    "freecad_name": "Part_CompOffset",
    "label": "Offset",
    "kind": "command",
    "command": "Part_CompOffset",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_comp_offset(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
