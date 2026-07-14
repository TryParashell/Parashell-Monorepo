from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "std_mass_properties",
    "freecad_name": "Std_MassProperties",
    "label": "Mass Properties",
    "kind": "command",
    "command": "Std_MassProperties",
    "index": 0,
    "workbench_id": None,
    "conditions": (),
}


@rpc_method
def std_mass_properties(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
