from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "std_link_import",
    "freecad_name": "Std_LinkImport",
    "label": "Import Links",
    "kind": "command",
    "command": "Std_LinkImport",
    "index": 0,
    "workbench_id": None,
    "conditions": (),
}


@rpc_method
def std_link_import(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
