from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "spreadsheet_foreground_color",
    "freecad_name": "Spreadsheet_ForegroundColor",
    "label": "Text / foreground color picker",
    "kind": "color_widget",
    "command": "",
    "index": 0,
    "workbench_id": "SpreadsheetWorkbench",
    "conditions": (),
    "channel": "foreground",
}


@rpc_method
def spreadsheet_foreground_color(
    self,
    color: list[float] | None = None,
    clear: bool = False,
) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION, color, clear)
