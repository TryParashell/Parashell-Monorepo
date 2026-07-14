from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "spreadsheet_align_center",
    "freecad_name": "Spreadsheet_AlignCenter",
    "label": "Align Horizontal Center",
    "kind": "command",
    "command": "Spreadsheet_AlignCenter",
    "index": 0,
    "workbench_id": "SpreadsheetWorkbench",
    "conditions": (),
}


@rpc_method
def spreadsheet_align_center(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
