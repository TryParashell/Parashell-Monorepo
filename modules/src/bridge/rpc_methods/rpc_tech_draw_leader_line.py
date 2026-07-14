from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_leader_line",
    "freecad_name": "TechDraw_LeaderLine",
    "label": "Leader Line",
    "kind": "command",
    "command": "TechDraw_LeaderLine",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_leader_line(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
