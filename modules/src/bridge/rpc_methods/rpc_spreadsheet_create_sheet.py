from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "spreadsheet_create_sheet",
    "freecad_name": "Spreadsheet_CreateSheet",
    "label": "New Spreadsheet",
    "kind": "command",
    "command": "Spreadsheet_CreateSheet",
    "index": 0,
    "workbench_id": "SpreadsheetWorkbench",
    "conditions": (),
}


@rpc_method
def spreadsheet_create_sheet(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
