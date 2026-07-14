from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_project_manager",
    "freecad_name": "BIM_ProjectManager",
    "label": "Setup Project",
    "kind": "command",
    "command": "BIM_ProjectManager",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_project_manager(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
