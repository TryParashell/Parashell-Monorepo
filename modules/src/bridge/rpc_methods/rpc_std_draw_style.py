from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "std_draw_style",
    "freecad_name": "Std_DrawStyle",
    "label": "Draw Style",
    "kind": "command",
    "command": "Std_DrawStyle",
    "index": 0,
    "workbench_id": None,
    "conditions": (),
}


@rpc_method
def std_draw_style(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
