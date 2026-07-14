from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_projection_on_surface",
    "freecad_name": "Part_ProjectionOnSurface",
    "label": "Project on Surface",
    "kind": "command",
    "command": "Part_ProjectionOnSurface",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_projection_on_surface(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
