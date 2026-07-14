from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_revolve",
    "freecad_name": "Part_Revolve",
    "label": "Revolve",
    "kind": "command",
    "command": "Part_Revolve",
    "index": 0,
    "workbench_id": "OpenSCADWorkbench",
    "conditions": (),
}


@rpc_method
def part_revolve(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
