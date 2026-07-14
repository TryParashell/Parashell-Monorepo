from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_extension_line_parallel",
    "freecad_name": "TechDraw_ExtensionLineParallel",
    "label": "Cosmetic Parallel Line",
    "kind": "command",
    "command": "TechDraw_ExtensionLineParallel",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_extension_line_parallel(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
