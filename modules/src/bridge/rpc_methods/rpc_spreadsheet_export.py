from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "spreadsheet_export",
    "freecad_name": "Spreadsheet_Export",
    "label": "Export Spreadsheet",
    "kind": "command",
    "command": "Spreadsheet_Export",
    "index": 0,
    "workbench_id": "SpreadsheetWorkbench",
    "conditions": (),
}


@rpc_method
def spreadsheet_export(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
