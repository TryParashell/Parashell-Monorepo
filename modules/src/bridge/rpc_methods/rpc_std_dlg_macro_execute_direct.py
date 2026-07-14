from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "std_dlg_macro_execute_direct",
    "freecad_name": "Std_DlgMacroExecuteDirect",
    "label": "Execute Macro",
    "kind": "command",
    "command": "Std_DlgMacroExecuteDirect",
    "index": 0,
    "workbench_id": None,
    "conditions": (),
}


@rpc_method
def std_dlg_macro_execute_direct(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
