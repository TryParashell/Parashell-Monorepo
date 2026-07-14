from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "assembly_insert_new_part",
    "freecad_name": "Assembly_InsertNewPart",
    "label": "New Part",
    "kind": "command",
    "command": "Assembly_InsertNewPart",
    "index": 0,
    "workbench_id": "AssemblyWorkbench",
    "conditions": (),
}


@rpc_method
def assembly_insert_new_part(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
