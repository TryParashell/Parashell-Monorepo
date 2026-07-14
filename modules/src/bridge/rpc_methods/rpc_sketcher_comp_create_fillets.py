from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_comp_create_fillets",
    "freecad_name": "Sketcher_CompCreateFillets",
    "label": "Fillet/Chamfer",
    "kind": "command",
    "command": "Sketcher_CompCreateFillets",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_comp_create_fillets(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
