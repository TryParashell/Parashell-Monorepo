from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_report_tools",
    "freecad_name": "BIM_ReportTools",
    "label": "Report Tools",
    "kind": "command",
    "command": "BIM_ReportTools",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_report_tools(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
