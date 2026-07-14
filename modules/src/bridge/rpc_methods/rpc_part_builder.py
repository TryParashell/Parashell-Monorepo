from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_builder",
    "freecad_name": "Part_Builder",
    "label": "Shape Builder",
    "kind": "command",
    "command": "Part_Builder",
    "index": 0,
    "workbench_id": "OpenSCADWorkbench",
    "conditions": (),
}


@rpc_method
def part_builder(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
