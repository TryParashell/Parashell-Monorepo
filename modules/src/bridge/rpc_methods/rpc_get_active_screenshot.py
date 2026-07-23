from __future__ import annotations

from rpc import *


@rpc_method
def get_active_screenshot(
    self,
    view_name: str = "Isometric",
    width: int | None = None,
    height: int | None = None,
    focus_object: str | None = None,
    display_mode: str | None = None,
    hide: list[str] | None = None,
    show_only: list[str] | None = None,
    highlight: list[str] | None = None,
    highlight_color: tuple | None = None,
    camera_mode: str | None = None,
) -> str | None:
    fd, tmp_path = tempfile.mkstemp(suffix=".png")
    os.close(fd)

    def screenshot_task():
        _engage_viewport_lock()
        try:
            return self._save_active_screenshot(
                tmp_path,
                view_name,
                width,
                height,
                focus_object,
                display_mode,
                hide,
                show_only,
                highlight,
                highlight_color,
                camera_mode,
            )
        finally:
            _release_viewport_lock()

    try:
        last_result = None
        for _ in range(2):
            rpc_request_queue.put(screenshot_task)
            last_result = rpc_response_queue.get(timeout=self.TIMEOUT)
            if last_result is not True:
                break
            encoded = _read_usable_viewport_screenshot(tmp_path)
            if encoded is not None:
                return encoded
        if last_result is True:
            FreeCAD.Console.PrintWarning(
                "Captured screenshot was blank or corrupt after retry; discarding.\n"
            )
            return ""
        FreeCAD.Console.PrintWarning(f"Failed to capture screenshot: {last_result}\n")
        return None
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
