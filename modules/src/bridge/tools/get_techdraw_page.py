from mcp.server.fastmcp import Context
from mcp.types import ImageContent, TextContent
from bridge import (
    _is_valid_png_b64,
    logger,
    get_parashell_connection,
    make_image_content,
    mcp,
    text_response,
)


@mcp.tool()
def get_techdraw_page(
    ctx: Context,
    page_name: str | None = None,
    doc_name: str | None = None,
    width: int | None = None,
    height: int | None = None,
) -> list[ImageContent | TextContent]:
    """render techdraw page"""
    result = get_parashell_connection().render_techdraw_page(
        page_name, doc_name, width, height
    )
    if result.get("success"):
        image_b64 = result.get("image")
        if image_b64 and _is_valid_png_b64(image_b64):
            size_kb = len(image_b64) * 3 / 4 / 1024
            target = page_name or "first page"
            size_part = f"{width}x{height}" if width and height else "auto-scaled"
            return [
                TextContent(
                    type="text",
                    text=f"Rendered TechDraw page ({target}, {size_part}). PNG ~{size_kb:.1f} KB.",
                ),
                make_image_content(image_b64),
            ]
        return text_response(
            "TechDraw page rendered but the image was empty or invalid."
        )
        if result.get("success"):
            image_b64 = result.get("image")
            if image_b64 and _is_valid_png_b64(image_b64):
                size_kb = len(image_b64) * 3 / 4 / 1024
                target = page_name or "first page"
                size_part = f"{width}x{height}" if width and height else "auto-scaled"
                return [
                    TextContent(
                        type="text",
                        text=f"Rendered TechDraw page ({target}, {size_part}). PNG ~{size_kb:.1f} KB.",
                    ),
                    make_image_content(image_b64),
                ]
            return text_response(
                "TechDraw page rendered but the image was empty or invalid."
            )
        return text_response(result.get("error", "Failed to render the TechDraw page."))
    except Exception as e:
        logger.error(f"Failed to render TechDraw page: {e}")
        return text_response(f"Failed to render TechDraw page: {e}")
