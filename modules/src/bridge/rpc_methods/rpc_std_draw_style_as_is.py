from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "std_draw_style_as_is",
    "freecad_name": "Std_DrawStyleAsIs",
    "label": "As Is",
    "kind": "indexed_action",
    "command": "Std_DrawStyle",
    "index": 0,
    "workbench_id": None,
    "conditions": (),
}


@rpc_method
def std_draw_style_as_is(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
