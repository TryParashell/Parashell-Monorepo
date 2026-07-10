from mcp.server.fastmcp import Context
from mcp.types import ImageContent, TextContent
from typing import Literal
from bridge import (
    _is_valid_png_b64,
    logger,
    get_parashell_connection,
    make_image_content,
    mcp,
    text_response,
)


@mcp.tool()
def get_view(
    ctx: Context,
    view_name: Literal[
        "Isometric",
        "Front",
        "Top",
        "Right",
        "Back",
        "Left",
        "Bottom",
        "Dimetric",
        "Trimetric",
    ],
    width: int | None = None,
    height: int | None = None,
    focus_object: str | None = None,
    display_mode: (
        Literal["Shaded", "Wireframe", "Flat Lines", "Hidden line", "Points", "As is"]
        | None
    ) = None,
    hide: list[str] | None = None,
    show_only: list[str] | None = None,
    highlight: list[str] | None = None,
    highlight_color: list[float] | None = None,
    camera_mode: Literal["Perspective", "Orthographic"] | None = None,
) -> list[ImageContent | TextContent]:
    """get view"""
    color_arg = tuple(highlight_color) if highlight_color else None
    screenshot = get_parashell_connection().get_active_screenshot(
        view_name,
        width,
        height,
        focus_object,
        display_mode,
        hide,
        show_only,
        highlight,
        color_arg,
        camera_mode,
    )
    if screenshot is not None and _is_valid_png_b64(screenshot):
        size_kb = len(screenshot) * 3 / 4 / 1024
        focus_part = f", focused on '{focus_object}'" if focus_object else ", fit-all"
        size_part = f"{width}x{height}" if width and height else "viewport size"
        overrides: list[str] = []
        if display_mode:
            overrides.append(f"display={display_mode}")
        if show_only:
            overrides.append(f"show_only={show_only}")
        if hide:
            overrides.append(f"hide={hide}")
        if highlight:
            overrides.append(f"highlight={highlight}")
        override_part = f". Overrides: {', '.join(overrides)}" if overrides else ""
        return [
            TextContent(
                type="text",
                text=f"Captured {view_name} view ({size_part}{focus_part}). PNG ~{size_kb:.1f} KB{override_part}.",
            ),
            make_image_content(screenshot),
        ]
    if screenshot is not None:
        return text_response(
            f"Failed to capture {view_name} view: the renderer returned an empty image. "
            "This usually means the active view does not support offscreen rendering, the "
            "document has no visible geometry, or the requested view preset is not "
            "available. Try a different view or verify that geometry exists."
        )
        if screenshot is not None and _is_valid_png_b64(screenshot):
            size_kb = len(screenshot) * 3 / 4 / 1024
            focus_part = f", focused on '{focus_object}'" if focus_object else ", fit-all"
            size_part = f"{width}x{height}" if width and height else "viewport size"
            overrides: list[str] = []
            if display_mode:
                overrides.append(f"display={display_mode}")
            if show_only:
                overrides.append(f"show_only={show_only}")
            if hide:
                overrides.append(f"hide={hide}")
            if highlight:
                overrides.append(f"highlight={highlight}")
            override_part = f". Overrides: {', '.join(overrides)}" if overrides else ""
            return [
                TextContent(
                    type="text",
                    text=f"Captured {view_name} view ({size_part}{focus_part}). PNG ~{size_kb:.1f} KB{override_part}.",
                ),
                make_image_content(screenshot),
            ]
        if screenshot is not None:
            return text_response(
                f"Failed to capture {view_name} view: the renderer returned an empty image. "
                "This usually means the active view does not support offscreen rendering, the "
                "document has no visible geometry, or the requested view preset is not "
                "available. Try a different view or verify that geometry exists."
            )
        return text_response(
            "Cannot get screenshot in the current view type (such as TechDraw or "
            "Spreadsheet). For TechDraw drawing pages, use get_techdraw_page to render "
            "the page to an image, or list_techdraw_pages to discover available pages."
        )
    except Exception as e:
        logger.error(f"Failed to get view: {e}")
        return text_response(f"Failed to get view: {e}")
