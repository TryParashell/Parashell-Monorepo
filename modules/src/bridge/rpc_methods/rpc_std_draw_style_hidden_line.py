from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "std_draw_style_hidden_line",
    "freecad_name": "Std_DrawStyleHiddenLine",
    "label": "Hidden Line",
    "kind": "indexed_action",
    "command": "Std_DrawStyle",
    "index": 3,
    "workbench_id": None,
    "conditions": (),
}


@rpc_method
def std_draw_style_hidden_line(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
