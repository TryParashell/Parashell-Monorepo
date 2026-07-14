from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_common",
    "freecad_name": "Part_Common",
    "label": "Intersection",
    "kind": "command",
    "command": "Part_Common",
    "index": 0,
    "workbench_id": "OpenSCADWorkbench",
    "conditions": (),
}


@rpc_method
def part_common(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
