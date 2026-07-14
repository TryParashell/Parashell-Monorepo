from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "std_dlg_macro_execute",
    "freecad_name": "Std_DlgMacroExecute",
    "label": "Macros",
    "kind": "command",
    "command": "Std_DlgMacroExecute",
    "index": 0,
    "workbench_id": None,
    "conditions": (),
}


@rpc_method
def std_dlg_macro_execute(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
