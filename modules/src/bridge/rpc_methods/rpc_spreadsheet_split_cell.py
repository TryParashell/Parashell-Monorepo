from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "spreadsheet_split_cell",
    "freecad_name": "Spreadsheet_SplitCell",
    "label": "Split Cell",
    "kind": "command",
    "command": "Spreadsheet_SplitCell",
    "index": 0,
    "workbench_id": "SpreadsheetWorkbench",
    "conditions": (),
}


@rpc_method
def spreadsheet_split_cell(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
