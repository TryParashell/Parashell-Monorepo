import argparse
import base64
import io
import json
import logging
import os
import urllib.error
import urllib.request
import xmlrpc.client
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Dict, Literal, Union

from mcp.server.fastmcp import Context, FastMCP
from mcp.types import ImageContent, TextContent

import validators

import calcinator
import discovery

logger = logging.getLogger("ParashellMCPserver")
logger.addHandler(logging.NullHandler())
logger.propagate = False

for _noisy in (
    "mcp",
    "mcp.server",
    "mcp.server.lowlevel",
    "mcp.server.lowlevel.server",
):
    logging.getLogger(_noisy).setLevel(logging.WARNING)


def _configure_standalone_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    )
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)
    root = logging.getLogger()
    if not root.handlers:
        root.setLevel(logging.WARNING)
        root.addHandler(handler)


_cortex_url: str | None = None


def _get_cortex_url() -> str:
    global _cortex_url
    if _cortex_url is None:
        override = os.environ.get("PARASHELL_CORTEX_URL", "").strip()
        if override:
            _cortex_url = discovery._service_url(override)
        else:
            _cortex_url = discovery.discover_cortex_url()
    return _cortex_url


ASSET_CREATION_STRATEGY = """
Asset Creation Strategy for Parashell MCP

Parashell is a fork of FreeCAD and is fully FreeCAD-compatible — its Python API,
object types (TypeIds like 'Part::Box', 'PartDesign::Body', 'Sketcher::SketchObject'),
and workbenches are identical to FreeCAD. When you call execute_code, the snippet
runs inside Parashell's interpreter, so import the API under its original names:
'import FreeCAD' and 'import FreeCADGui', exactly as in FreeCAD.

When creating content in Parashell, always follow these steps:

0. Before starting any task, always use get_objects() to confirm the current state of the document.

1. Utilize the parts library:
   - Check available parts using get_parts_list().
   - If the required part exists in the library, use insert_part_from_library() to insert it into your document.

2. If the appropriate asset is not available in the parts library:
   - Create basic shapes (e.g., cubes, cylinders, spheres) using create_object().
   - Adjust and define detailed properties of the shapes as necessary using edit_object().

3. Always assign clear and descriptive names to objects when adding them to the document.

4. Explicitly set the position, scale, and rotation properties of created or inserted objects using edit_object() to ensure proper spatial relationships.

5. After editing an object, always verify that the set properties have been correctly applied by using get_object().

6. If detailed customization or specialized operations are necessary, use execute_code() to run custom Python scripts.

Only revert to basic creation methods in the following cases:
- When the required asset is not available in the parts library.
- When a basic shape is explicitly requested.
- When creating complex shapes requires custom scripting.
"""

ToolResponse = list[Union[TextContent, ImageContent]]

_MAX_IMAGE_PIXELS = 1_000_000


def text_response(message: str) -> ToolResponse:
    return [TextContent(type="text", text=message)]


def json_response(data: object) -> ToolResponse:
    return text_response(json.dumps(data, ensure_ascii=False, indent=2, default=str))


def cap_image_megapixels(image_b64: str, max_pixels: int = _MAX_IMAGE_PIXELS) -> str:
    if not image_b64:
        return image_b64
    try:
        from PIL import Image
    except ImportError:
        return image_b64
    try:
        raw = base64.b64decode(image_b64)
    except (ValueError, TypeError):
        return image_b64
    try:
        with Image.open(io.BytesIO(raw)) as img:
            width, height = img.size
            pixels = width * height
            if pixels <= max_pixels or width == 0 or height == 0:
                return image_b64
            scale = (max_pixels / float(pixels)) ** 0.5
            new_width = max(1, int(width * scale))
            new_height = max(1, int(height * scale))
            resized = img.convert("RGB").resize((new_width, new_height), Image.LANCZOS)
            buf = io.BytesIO()
            resized.save(buf, format="PNG", optimize=True)
            return base64.b64encode(buf.getvalue()).decode("utf-8")
    except Exception as e:
        logger.warning(f"Failed to cap image megapixels: {e}")
        return image_b64


_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_PNG_IEND = b"IEND\xaeB`\x82"
_MIN_PNG_SIZE = 67


def _is_valid_png_b64(image_b64: str) -> bool:
    if not image_b64 or not isinstance(image_b64, str):
        return False
    try:
        raw = base64.b64decode(image_b64, validate=False)
    except (ValueError, TypeError):
        return False
    if len(raw) < _MIN_PNG_SIZE:
        return False
    if not raw.startswith(_PNG_SIGNATURE):
        return False
    if not raw.rstrip().endswith(_PNG_IEND):
        return False
    return True


def make_image_content(image_b64: str) -> ImageContent:
    return ImageContent(
        type="image", data=cap_image_megapixels(image_b64), mimeType="image/png"
    )


def image_content_or_text(
    image_b64: str | None, fallback_text: str
) -> list[TextContent | ImageContent]:
    if image_b64 and _is_valid_png_b64(image_b64):
        return [make_image_content(image_b64)]
    return [TextContent(type="text", text=fallback_text)]


def append_image_if_valid(
    response: list[TextContent | ImageContent], image_b64: str | None
) -> list[TextContent | ImageContent]:
    if image_b64 and _is_valid_png_b64(image_b64):
        return [*response, make_image_content(image_b64)]
    return response


def add_screenshot_if_available(
    response: ToolResponse, screenshot: str | None, only_text_feedback: bool
) -> ToolResponse:
    if only_text_feedback or screenshot is None:
        return response
    if not _is_valid_png_b64(screenshot):
        logger.warning("Discarding empty or invalid screenshot from response")
        return response
    return [
        *response,
        make_image_content(screenshot),
    ]


def _format_autosave_summary(autosave_res: dict[str, Any]) -> str:
    if not autosave_res.get("success"):
        return f"Autosave error: {autosave_res.get('error', 'unknown error')}"
    results = autosave_res.get("results") or []
    if not results:
        return "Autosave: no open documents."
    saved = [r for r in results if r.get("saved")]
    skipped = [r for r in results if not r.get("saved")]
    parts = [f"Autosave: {len(saved)} saved, {len(skipped)} skipped."]
    for r in saved:
        parts.append(f"  - {r['name']} -> {r['path']}")
    for r in skipped:
        parts.append(f"  - {r['name']} skipped: {r.get('reason', 'unknown')}")
    return "\n".join(parts)


def _compose_diff_image(
    before_b64: str,
    after_b64: str,
    title: str,
    label_before: str,
    label_after: str,
) -> tuple[str, dict[str, Any]]:
    from PIL import Image, ImageDraw, ImageFont, ImageChops

    img_a = Image.open(io.BytesIO(base64.b64decode(before_b64))).convert("RGB")
    img_b = Image.open(io.BytesIO(base64.b64decode(after_b64))).convert("RGB")

    target_w = max(img_a.width, img_b.width)
    target_h = max(img_a.height, img_b.height)
    if (img_a.width, img_a.height) != (target_w, target_h):
        img_a = img_a.resize((target_w, target_h), Image.LANCZOS)
    if (img_b.width, img_b.height) != (target_w, target_h):
        img_b = img_b.resize((target_w, target_h), Image.LANCZOS)

    diff = ImageChops.difference(img_a, img_b)
    diff_l = diff.convert("L")
    diff_pixels = diff_l.getdata()
    total = target_w * target_h
    changed = sum(1 for v in diff_pixels if v > 8)
    pct_changed = changed / total * 100.0 if total else 0.0

    diff_overlay = Image.new("RGB", (target_w, target_h), (15, 15, 25))
    mask = diff_l.point(lambda v: 255 if v > 8 else 0)
    red_layer = Image.new("RGB", (target_w, target_h), (240, 80, 80))
    diff_overlay.paste(red_layer, (0, 0), mask)

    padding = 6
    label_h = 24
    summary_h = 30
    panel_w = target_w * 3 + padding * 4
    panel_h = target_h + padding * 3 + label_h + 30 + summary_h
    canvas = Image.new("RGB", (panel_w, panel_h), (22, 22, 22))
    draw = ImageDraw.Draw(canvas)

    try:
        font = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14
        )
    except Exception:
        try:
            font = ImageFont.truetype("arial.ttf", 14)
        except Exception:
            font = ImageFont.load_default()

    draw.rectangle([0, 0, panel_w, 30], fill=(20, 20, 35))
    if title:
        try:
            bbox_t = draw.textbbox((0, 0), title, font=font)
            tw = bbox_t[2] - bbox_t[0]
            draw.text(((panel_w - tw) // 2, 8), title, fill=(230, 230, 240), font=font)
        except Exception:
            draw.text((10, 8), title, fill=(230, 230, 240), font=font)

    y_top = 30 + padding
    for i, (lbl, im) in enumerate(
        [(label_before, img_a), (label_after, img_b), ("Diff", diff_overlay)]
    ):
        x = padding + i * (target_w + padding)
        draw.rectangle([x, y_top, x + target_w, y_top + label_h], fill=(40, 40, 50))
        try:
            bbox_t = draw.textbbox((0, 0), lbl, font=font)
            tw = bbox_t[2] - bbox_t[0]
            draw.text(
                (x + (target_w - tw) // 2, y_top + 4),
                lbl,
                fill=(220, 230, 240),
                font=font,
            )
        except Exception:
            draw.text((x + 4, y_top + 4), lbl, fill=(220, 230, 240), font=font)
        canvas.paste(im, (x, y_top + label_h))

    summary = f"Changed pixels: {changed} / {total} ({pct_changed:.2f}%)"
    draw.text((padding, panel_h - 24), summary, fill=(220, 220, 230), font=font)

    buf = io.BytesIO()
    canvas.save(buf, format="PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode("utf-8"), {
        "width": target_w,
        "height": target_h,
        "changed_pixels": int(changed),
        "total_pixels": int(total),
        "percent_changed": float(pct_changed),
    }


def _draw_overlay_image(
    base_b64: str,
    title: str,
    bbox_lines: list[str],
    measurements: list[dict[str, Any]],
    show_axis_legend: bool,
) -> str:
    from PIL import Image, ImageDraw, ImageFont

    img = Image.open(io.BytesIO(base64.b64decode(base_b64))).convert("RGB")
    draw = ImageDraw.Draw(img, "RGBA")

    try:
        font = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14
        )
        font_small = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12
        )
    except Exception:
        try:
            font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 14)
            font_small = font
        except Exception:
            try:
                font = ImageFont.truetype("arial.ttf", 14)
                font_small = font
            except Exception:
                font = ImageFont.load_default()
                font_small = font

    width, height = img.size

    if title:
        bar_height = 30
        draw.rectangle([0, 0, width, bar_height], fill=(20, 20, 30, 200))
        try:
            bbox_t = draw.textbbox((0, 0), title, font=font)
            tw = bbox_t[2] - bbox_t[0]
            draw.text(
                ((width - tw) // 2, (bar_height - (bbox_t[3] - bbox_t[1])) // 2),
                title,
                fill=(240, 240, 240),
                font=font,
            )
        except Exception:
            draw.text((10, 8), title, fill=(240, 240, 240), font=font)

    if bbox_lines:
        line_h = 18
        panel_w = max(
            180,
            max(
                (draw.textlength(line, font=font_small) for line in bbox_lines),
                default=180,
            )
            + 20,
        )
        panel_h = line_h * len(bbox_lines) + 16
        x0 = 10
        y0 = height - panel_h - 10
        draw.rectangle(
            [x0, y0, x0 + panel_w, y0 + panel_h],
            fill=(20, 20, 30, 220),
            outline=(120, 200, 255, 220),
            width=1,
        )
        for i, line in enumerate(bbox_lines):
            draw.text(
                (x0 + 10, y0 + 8 + i * line_h),
                line,
                fill=(220, 230, 240),
                font=font_small,
            )

    if show_axis_legend:
        leg_w = 92
        leg_h = 92
        cx = width - leg_w - 10
        cy = 10 if not title else 40
        draw.rectangle(
            [cx, cy, cx + leg_w, cy + leg_h],
            fill=(15, 15, 25, 210),
            outline=(80, 80, 100, 220),
            width=1,
        )
        origin = (cx + 24, cy + leg_h - 24)
        draw.line(
            [origin, (origin[0] + 50, origin[1])], fill=(220, 60, 60, 255), width=3
        )
        draw.text(
            (origin[0] + 54, origin[1] - 8), "X", fill=(220, 60, 60), font=font_small
        )
        draw.line(
            [origin, (origin[0], origin[1] - 50)], fill=(80, 200, 80, 255), width=3
        )
        draw.text(
            (origin[0] - 4, origin[1] - 70), "Y", fill=(80, 200, 80), font=font_small
        )
        draw.line(
            [origin, (origin[0] - 30, origin[1] - 30)],
            fill=(80, 140, 240, 255),
            width=3,
        )
        draw.text(
            (origin[0] - 44, origin[1] - 44), "Z", fill=(80, 140, 240), font=font_small
        )

    if measurements:
        right_panel_lines: list[str] = []
        for m in measurements:
            label = str(m.get("label") or f"{m.get('a','?')}\u2192{m.get('b','?')}")
            distance = m.get("distance")
            if distance is None:
                continue
            right_panel_lines.append(f"{label}: {distance:.3f} mm")
            for axis_key, axis_label in (
                ("distance_x", "dx"),
                ("distance_y", "dy"),
                ("distance_z", "dz"),
            ):
                if m.get(axis_key) is not None and m.get(axis_key, 0) > 1e-6:
                    right_panel_lines.append(f"  {axis_label}: {m[axis_key]:.3f}")

        if right_panel_lines:
            line_h = 16
            panel_w = max(
                180,
                max(
                    (
                        draw.textlength(line, font=font_small)
                        for line in right_panel_lines
                    ),
                    default=180,
                )
                + 20,
            )
            panel_h = line_h * len(right_panel_lines) + 16
            x0 = width - panel_w - 10
            y0 = height - panel_h - 10
            draw.rectangle(
                [x0, y0, x0 + panel_w, y0 + panel_h],
                fill=(20, 20, 30, 220),
                outline=(255, 200, 80, 220),
                width=1,
            )
            for i, line in enumerate(right_panel_lines):
                draw.text(
                    (x0 + 10, y0 + 8 + i * line_h),
                    line,
                    fill=(245, 230, 200),
                    font=font_small,
                )

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def _fit_into_cell(img, box_w: int, box_h: int, bg: tuple = (22, 22, 22)):
    from PIL import Image

    box_w = max(1, int(box_w))
    box_h = max(1, int(box_h))
    src_w, src_h = img.size
    cell = Image.new("RGB", (box_w, box_h), bg)
    if src_w <= 0 or src_h <= 0:
        return cell
    scale = min(box_w / src_w, box_h / src_h)
    new_w = max(1, min(box_w, int(round(src_w * scale))))
    new_h = max(1, min(box_h, int(round(src_h * scale))))
    resized = img.resize((new_w, new_h), Image.LANCZOS)
    cell.paste(resized, ((box_w - new_w) // 2, (box_h - new_h) // 2))
    return cell


def _composite_ortho_views(views_data: dict[str, str], tile_w: int, tile_h: int) -> str:
    from PIL import Image, ImageDraw, ImageFont

    standard_order = ["Front", "Right", "Top", "Back", "Left", "Bottom", "Isometric"]
    ortho = [(k, v) for k, v in views_data.items() if k != "Isometric"]
    ortho.sort(
        key=lambda x: standard_order.index(x[0]) if x[0] in standard_order else 99
    )
    iso = [(k, v) for k, v in views_data.items() if k == "Isometric"]

    cols = 3
    padding = 6
    label_h = 28
    border = 2

    rows = (len(ortho) + cols - 1) // cols
    total_rows = rows + (1 if iso else 0)
    total_w = cols * tile_w + (cols + 1) * padding
    total_h = total_rows * (tile_h + label_h) + (total_rows + 1) * padding

    canvas = Image.new("RGB", (total_w, total_h), (22, 22, 22))
    draw = ImageDraw.Draw(canvas)

    try:
        font = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14
        )
        font_small = font
    except Exception:
        try:
            font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 14)
            font_small = font
        except Exception:
            font = ImageFont.load_default()
            font_small = font

    label_bg = (40, 40, 40)
    label_fg = (210, 210, 210)
    border_col = (60, 60, 60)

    for i, (name, b64data) in enumerate(ortho):
        row = i // cols
        col = i % cols
        x = padding + col * (tile_w + padding)
        y = padding + row * (tile_h + label_h + padding)

        draw.rectangle(
            [
                x - border,
                y - border,
                x + tile_w + border,
                y + tile_h + label_h + border,
            ],
            fill=border_col,
        )
        draw.rectangle([x, y, x + tile_w, y + label_h], fill=label_bg)

        try:
            bbox = draw.textbbox((0, 0), name, font=font)
            tw = bbox[2] - bbox[0]
            draw.text(
                (x + (tile_w - tw) // 2, y + (label_h - (bbox[3] - bbox[1])) // 2),
                name,
                fill=label_fg,
                font=font,
            )
        except Exception:
            draw.text((x + 4, y + 6), name, fill=label_fg, font=font)

        try:
            tile_img = _fit_into_cell(
                Image.open(io.BytesIO(base64.b64decode(b64data))).convert("RGB"),
                tile_w,
                tile_h,
            )
            canvas.paste(tile_img, (x, y + label_h))
        except Exception as e:
            draw.rectangle(
                [x, y + label_h, x + tile_w, y + label_h + tile_h], fill=(40, 10, 10)
            )
            draw.text(
                (x + 4, y + label_h + 4),
                f"Error: {e}",
                fill=(200, 80, 80),
                font=font_small,
            )

    if iso:
        name, b64data = iso[0]
        iso_w = total_w - 2 * padding
        iso_h = tile_h
        x = padding
        y = padding + rows * (tile_h + label_h + padding)

        draw.rectangle(
            [x - border, y - border, x + iso_w + border, y + iso_h + label_h + border],
            fill=border_col,
        )
        draw.rectangle([x, y, x + iso_w, y + label_h], fill=(50, 40, 60))

        try:
            bbox = draw.textbbox((0, 0), name, font=font)
            tw = bbox[2] - bbox[0]
            draw.text(
                (x + (iso_w - tw) // 2, y + (label_h - (bbox[3] - bbox[1])) // 2),
                name,
                fill=(200, 180, 230),
                font=font,
            )
        except Exception:
            draw.text((x + 4, y + 6), name, fill=(200, 180, 230), font=font)

        try:
            tile_img = _fit_into_cell(
                Image.open(io.BytesIO(base64.b64decode(b64data))).convert("RGB"),
                iso_w,
                iso_h,
            )
            canvas.paste(tile_img, (x, y + label_h))
        except Exception as e:
            draw.rectangle(
                [x, y + label_h, x + iso_w, y + label_h + iso_h], fill=(40, 10, 10)
            )
            draw.text(
                (x + 4, y + label_h + 4),
                f"Error: {e}",
                fill=(200, 80, 80),
                font=font_small,
            )

    buf = io.BytesIO()
    canvas.save(buf, format="PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


class ParashellConnection:
    def __init__(self, host: str, port: int, token: str):
        self.server = discovery.make_server_proxy(host, port, token)

    def disconnect(self) -> None:
        transport = getattr(self.server, "_ServerProxy__transport", None)
        close = getattr(transport, "close", None)
        if callable(close):
            close()

    def ping(self) -> bool:
        return self.server.ping()

    def create_document(self, name: str) -> dict[str, Any]:
        return self.server.create_document(name)

    def create_object(
        self, doc_name: str, obj_data: dict[str, Any], transaction_id: str
    ) -> dict[str, Any]:
        return self.server.create_object(doc_name, obj_data, transaction_id)

    def edit_object(
        self,
        doc_name: str,
        obj_name: str,
        obj_data: dict[str, Any],
        transaction_id: str,
    ) -> dict[str, Any]:
        return self.server.edit_object(doc_name, obj_name, obj_data, transaction_id)

    def delete_object(
        self, doc_name: str, obj_name: str, transaction_id: str
    ) -> dict[str, Any]:
        return self.server.delete_object(doc_name, obj_name, transaction_id)

    def insert_part_from_library(
        self, relative_path: str, transaction_id: str
    ) -> dict[str, Any]:
        return self.server.insert_part_from_library(relative_path, transaction_id)

    def execute_code(self, code: str, transaction_id: str) -> dict[str, Any]:
        return self.server.execute_code(code, transaction_id)

    def request_code_approval(
        self, code: str, tag: str = "", reason: str = "", expected_action: str = ""
    ) -> dict[str, Any]:
        return self.server.request_code_approval(code, tag, reason, expected_action)

    def autosave(
        self, doc_name: str | None = None, fallback_dir: str | None = None
    ) -> dict[str, Any]:
        return self.server.autosave(doc_name, fallback_dir)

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
        try:
            result = self.server.check_screenshot_support()
            if not result.get("success", False) or not result.get("supported", False):
                logger.info("Screenshot unavailable in current view")
                return None
            return self.server.get_active_screenshot(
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
        except Exception as e:
            logger.error(f"Error getting screenshot: {e}")
            return None

    def get_ortho_views(
        self,
        views: list[str] | None = None,
        tile_width: int = 800,
        tile_height: int = 600,
        focus_object: str | None = None,
        display_mode: str | None = None,
        hide: list[str] | None = None,
        show_only: list[str] | None = None,
        highlight: list[str] | None = None,
        highlight_color: tuple | None = None,
        camera_mode: str | None = None,
    ) -> dict[str, str]:
        try:
            return self.server.get_ortho_views(
                views or [],
                tile_width,
                tile_height,
                focus_object,
                display_mode,
                hide,
                show_only,
                highlight,
                highlight_color,
                camera_mode,
            )
        except Exception as e:
            logger.error(f"Error getting ortho views: {e}")
            return {}

    def get_sketch_view(
        self,
        doc_name: str,
        sketch_name: str,
        width: int | None = None,
        height: int | None = None,
    ) -> str | None:
        try:
            result = self.server.check_screenshot_support()
            if not result.get("success", False) or not result.get("supported", False):
                logger.info("Screenshot unavailable in current view")
                return None
            return self.server.get_sketch_view(doc_name, sketch_name, width, height)
        except Exception as e:
            logger.error(f"Error getting sketch view: {e}")
            return None

    def take_snapshot(self, doc_name: str, include_subelements: bool) -> dict[str, Any]:
        return self.server.take_snapshot(doc_name, include_subelements)

    def move_viewport(
        self,
        action: str,
        params: dict[str, Any] | None = None,
        take_screenshot: bool = True,
        width: int | None = None,
        height: int | None = None,
    ) -> dict[str, Any]:
        try:
            return self.server.move_viewport(
                action, params or {}, take_screenshot, width, height
            )
        except Exception as e:
            logger.error(f"Error in move_viewport: {e}")
            return {"success": False, "error": str(e), "screenshot": None}

    def reset_view(
        self,
        take_screenshot: bool = True,
        width: int | None = None,
        height: int | None = None,
    ) -> dict[str, Any]:
        try:
            return self.server.reset_view(take_screenshot, width, height)
        except Exception as e:
            logger.error(f"Error in reset_view: {e}")
            return {"success": False, "error": str(e), "screenshot": None}

    def get_objects(self, doc_name: str) -> list[dict[str, Any]]:
        return self.server.get_objects(doc_name)

    def get_object(self, doc_name: str, obj_name: str) -> dict[str, Any]:
        return self.server.get_object(doc_name, obj_name)

    def get_selection(self) -> dict[str, Any]:
        return self.server.get_selection()

    def create_spreadsheet(
        self, doc_name: str, name: str, label: str | None = None
    ) -> dict[str, Any]:
        return self.server.create_spreadsheet(doc_name, name, label)

    def list_spreadsheets(self, doc_name: str) -> dict[str, Any]:
        return self.server.list_spreadsheets(doc_name)

    def get_spreadsheet(
        self, doc_name: str, sheet_name: str, cell_range: list[str] | str | None = None
    ) -> dict[str, Any]:
        return self.server.get_spreadsheet(doc_name, sheet_name, cell_range)

    def set_spreadsheet_cells(
        self,
        doc_name: str,
        sheet_name: str,
        cells: dict[str, Any],
        recompute: bool = True,
    ) -> dict[str, Any]:
        return self.server.set_spreadsheet_cells(doc_name, sheet_name, cells, recompute)

    def clear_spreadsheet_cells(
        self,
        doc_name: str,
        sheet_name: str,
        ranges: list[str],
        recompute: bool = True,
    ) -> dict[str, Any]:
        return self.server.clear_spreadsheet_cells(
            doc_name, sheet_name, ranges, recompute
        )

    def set_spreadsheet_aliases(
        self,
        doc_name: str,
        sheet_name: str,
        aliases: dict[str, str],
        recompute: bool = True,
    ) -> dict[str, Any]:
        return self.server.set_spreadsheet_aliases(
            doc_name, sheet_name, aliases, recompute
        )

    def style_spreadsheet_cells(
        self,
        doc_name: str,
        sheet_name: str,
        targets: list[str],
        style: list[str] | None,
        foreground: list[float] | None,
        background: list[float] | None,
        alignment: list[str] | None,
        display_unit: str | None,
        style_options: str,
        recompute: bool,
    ) -> dict[str, Any]:
        return self.server.style_spreadsheet_cells(
            doc_name,
            sheet_name,
            targets,
            style,
            foreground,
            background,
            alignment,
            display_unit,
            style_options,
            recompute,
        )

    def set_spreadsheet_dimensions(
        self,
        doc_name: str,
        sheet_name: str,
        column_widths: dict[str, int] | None,
        row_heights: dict[str, int] | None,
        recompute: bool,
    ) -> dict[str, Any]:
        return self.server.set_spreadsheet_dimensions(
            doc_name, sheet_name, column_widths, row_heights, recompute
        )

    def merge_spreadsheet_cells(
        self,
        doc_name: str,
        sheet_name: str,
        ranges: list[str],
        action: str,
        recompute: bool,
    ) -> dict[str, Any]:
        return self.server.merge_spreadsheet_cells(
            doc_name, sheet_name, ranges, action, recompute
        )

    def modify_spreadsheet_structure(
        self,
        doc_name: str,
        sheet_name: str,
        operation: str,
        index: str,
        count: int,
        recompute: bool,
    ) -> dict[str, Any]:
        return self.server.modify_spreadsheet_structure(
            doc_name, sheet_name, operation, index, count, recompute
        )

    def import_spreadsheet_csv(
        self,
        doc_name: str,
        sheet_name: str,
        file_path: str,
        delimiter: str,
        recompute: bool,
    ) -> dict[str, Any]:
        return self.server.import_spreadsheet_csv(
            doc_name, sheet_name, file_path, delimiter, recompute
        )

    def export_spreadsheet_csv(
        self, doc_name: str, sheet_name: str, file_path: str, delimiter: str
    ) -> dict[str, Any]:
        return self.server.export_spreadsheet_csv(
            doc_name, sheet_name, file_path, delimiter
        )

    def get_parts_list(self) -> list[str]:
        return self.server.get_parts_list()

    def get_sketch(self, doc_name: str, sketch_name: str) -> dict[str, Any]:
        return self.server.get_sketch(doc_name, sketch_name)

    def edit_sketch_geometry(
        self,
        doc_name: str,
        sketch_name: str,
        operation: str,
        geometry: list[dict[str, Any]] | None,
        delete_indices: list[int] | None,
        recompute: bool,
    ) -> dict[str, Any]:
        return self.server.edit_sketch_geometry(
            doc_name, sketch_name, operation, geometry, delete_indices, recompute
        )

    def add_sketch_constraints(
        self,
        doc_name: str,
        sketch_name: str,
        constraints: list[dict[str, Any]],
        recompute: bool,
    ) -> dict[str, Any]:
        return self.server.add_sketch_constraints(
            doc_name, sketch_name, constraints, recompute
        )

    def clear_sketch_constraints(
        self,
        doc_name: str,
        sketch_name: str,
        indices: list[int] | None,
        recompute: bool,
    ) -> dict[str, Any]:
        return self.server.clear_sketch_constraints(
            doc_name, sketch_name, indices, recompute
        )

    def recompute_document(
        self,
        doc_name: str | None,
        force: bool,
        clear_redo: bool,
    ) -> dict[str, Any]:
        return self.server.recompute_document(doc_name, force, clear_redo)

    def check_objects(
        self,
        doc_name: str,
        obj_names: list[str] | None,
        only_unhealthy: bool,
    ) -> dict[str, Any]:
        return self.server.check_objects(doc_name, obj_names, only_unhealthy)

    def get_shape_info(self, doc_name: str, obj_name: str) -> dict[str, Any]:
        return self.server.get_shape_info(doc_name, obj_name)

    def get_world_state(
        self,
        doc_name: str | None,
        include_feature_tree: bool,
        include_geometry: bool,
        max_objects: int,
    ) -> dict[str, Any]:
        return self.server.get_world_state(
            doc_name, include_feature_tree, include_geometry, max_objects
        )

    def get_feature_tree(
        self,
        doc_name: str,
        body_name: str | None,
        include_orphans: bool,
    ) -> dict[str, Any]:
        return self.server.get_feature_tree(doc_name, body_name, include_orphans)

    def check_geometry(
        self,
        doc_name: str,
        obj_names: list[str] | None,
        run_bop_check: bool,
        min_edge_length: float,
        min_face_area: float,
        only_invalid: bool,
    ) -> dict[str, Any]:
        return self.server.check_geometry(
            doc_name,
            obj_names,
            run_bop_check,
            min_edge_length,
            min_face_area,
            only_invalid,
        )

    def analyze_mass_properties(
        self,
        doc_name: str,
        target: str,
        density: float | None,
    ) -> dict[str, Any]:
        return self.server.analyze_mass_properties(doc_name, target, density)

    def verify_solid(
        self,
        doc_name: str,
        target: str,
        samples: int,
        tolerance: float,
        expected_solids: int,
        min_fill_ratio: float,
        max_volume_discrepancy: float,
    ) -> dict[str, Any]:
        return self.server.verify_solid(
            doc_name,
            target,
            samples,
            tolerance,
            expected_solids,
            min_fill_ratio,
            max_volume_discrepancy,
        )

    def check_interferences(
        self,
        doc_name: str,
        obj_names: list[str] | None,
        clearance: float,
        compute_volume: bool,
    ) -> dict[str, Any]:
        return self.server.check_interferences(
            doc_name, obj_names, clearance, compute_volume
        )

    def validate_document(
        self,
        doc_name: str,
        deep_geometry: bool,
        run_bop_check: bool,
    ) -> dict[str, Any]:
        return self.server.validate_document(doc_name, deep_geometry, run_bop_check)

    def list_documents(self) -> list[str]:
        return self.server.list_documents()

    def list_techdraw_pages(self, doc_name: str | None = None) -> dict[str, Any]:
        return self.server.list_techdraw_pages(doc_name)

    def render_techdraw_page(
        self,
        page_name: str | None = None,
        doc_name: str | None = None,
        width: int | None = None,
        height: int | None = None,
    ) -> dict[str, Any]:
        return self.server.render_techdraw_page(page_name, doc_name, width, height)

    def create_objects(
        self, doc_name: str, items: list[dict[str, Any]], recompute: bool
    ) -> dict[str, Any]:
        return self.server.create_objects(doc_name, items, recompute)

    def create_pattern(
        self,
        doc_name: str,
        source_object: str,
        kind: str,
        count: int,
        params: dict[str, Any] | None,
        copy_mode: str,
        name_prefix: str | None,
        recompute: bool,
    ) -> dict[str, Any]:
        return self.server.create_pattern(
            doc_name,
            source_object,
            kind,
            count,
            params or {},
            copy_mode,
            name_prefix,
            recompute,
        )

    def make_ring(
        self, doc_name: str, name: str, params: dict[str, Any], recompute: bool
    ) -> dict[str, Any]:
        return self.server.make_ring(doc_name, name, params, recompute)

    def make_strut_between_points(
        self, doc_name: str, name: str, params: dict[str, Any], recompute: bool
    ) -> dict[str, Any]:
        return self.server.make_strut_between_points(doc_name, name, params, recompute)

    def make_segment_between_points(
        self, doc_name: str, name: str, params: dict[str, Any], recompute: bool
    ) -> dict[str, Any]:
        return self.server.make_segment_between_points(
            doc_name, name, params, recompute
        )

    def make_gear(
        self, doc_name: str, name: str, params: dict[str, Any], recompute: bool
    ) -> dict[str, Any]:
        return self.server.make_gear(doc_name, name, params, recompute)

    def boolean_op(
        self,
        doc_name: str,
        operation: str,
        operands: list[str],
        result_name: str | None,
        delete_operands: bool,
        recompute: bool,
        verify_growth: bool = True,
    ) -> dict[str, Any]:
        return self.server.boolean_op(
            doc_name,
            operation,
            operands,
            result_name,
            delete_operands,
            recompute,
            verify_growth,
        )

    def make_hollow_box(
        self, doc_name: str, name: str, params: dict[str, Any], recompute: bool
    ) -> dict[str, Any]:
        return self.server.make_hollow_box(doc_name, name, params, recompute)

    def make_hollow_cylinder(
        self, doc_name: str, name: str, params: dict[str, Any], recompute: bool
    ) -> dict[str, Any]:
        return self.server.make_hollow_cylinder(doc_name, name, params, recompute)

    def make_arch_opening(
        self, doc_name: str, name: str, params: dict[str, Any], recompute: bool
    ) -> dict[str, Any]:
        return self.server.make_arch_opening(doc_name, name, params, recompute)

    def make_crenellated_wall(
        self, doc_name: str, name: str, params: dict[str, Any], recompute: bool
    ) -> dict[str, Any]:
        return self.server.make_crenellated_wall(doc_name, name, params, recompute)

    def make_pyramid(
        self, doc_name: str, name: str, params: dict[str, Any], recompute: bool
    ) -> dict[str, Any]:
        return self.server.make_pyramid(doc_name, name, params, recompute)

    def make_sketch_extrude(
        self, doc_name: str, name: str, params: dict[str, Any], recompute: bool
    ) -> dict[str, Any]:
        return self.server.make_sketch_extrude(doc_name, name, params, recompute)

    def set_appearance(
        self, doc_name: str, targets: list[str], properties: dict[str, Any]
    ) -> dict[str, Any]:
        return self.server.set_appearance(doc_name, targets, properties)

    def get_bounding_box(self, doc_name: str, target: str) -> dict[str, Any]:
        return self.server.get_bounding_box(doc_name, target)

    def measure_distance(self, doc_name: str, a, b) -> dict[str, Any]:
        return self.server.measure_distance(doc_name, a, b)

    def create_group(
        self, doc_name: str, name: str, members: list[str] | None, parent: str | None
    ) -> dict[str, Any]:
        return self.server.create_group(doc_name, name, members or [], parent)

    def add_to_group(
        self, doc_name: str, group: str, members: list[str]
    ) -> dict[str, Any]:
        return self.server.add_to_group(doc_name, group, members)

    def remove_from_group(
        self, doc_name: str, group: str, members: list[str]
    ) -> dict[str, Any]:
        return self.server.remove_from_group(doc_name, group, members)

    def transaction_create(
        self, doc_name: str, label: str | None = None, reason: str | None = None
    ) -> dict[str, Any]:
        return self.server.transaction_create(doc_name, label, reason)

    def transaction_plan(self, transaction_id: str) -> dict[str, Any]:
        return self.server.transaction_plan(transaction_id)

    def transaction_apply(self, transaction_id: str) -> dict[str, Any]:
        return self.server.transaction_apply(transaction_id)

    def transaction_cancel(self, transaction_id: str) -> dict[str, Any]:
        return self.server.transaction_cancel(transaction_id)

    def transaction_delete(self, transaction_id: str) -> dict[str, Any]:
        return self.server.transaction_delete(transaction_id)

    def transaction_list(self, doc_name: str | None = None) -> dict[str, Any]:
        return self.server.transaction_list(doc_name)

    def transaction_get(self, transaction_id: str) -> dict[str, Any]:
        return self.server.transaction_get(transaction_id)

    def rollback_to_transaction(self, transaction_id: str) -> dict[str, Any]:
        return self.server.rollback_to_transaction(transaction_id)

    def is_file_saved(self, doc_name: str | None = None) -> dict[str, Any]:
        return self.server.is_file_saved(doc_name)

    def request_file_save(
        self, doc_name: str | None = None, suggested_name: str | None = None
    ) -> dict[str, Any]:
        return self.server.request_file_save(doc_name, suggested_name)

    def check_screenshot_support(self) -> dict[str, Any]:
        return self.server.check_screenshot_support()


@dataclass
class ServerState:
    only_text_feedback: bool = False
    rpc_host: str | None = None
    rpc_port: int | None = None
    rpc_token: str | None = None
    parashell_connection: ParashellConnection | None = None
    view_baselines: dict[str, str] = field(default_factory=dict)


state = ServerState()


@asynccontextmanager
async def server_lifespan(server: FastMCP) -> AsyncIterator[Dict[str, Any]]:
    try:
        logger.info("ParashellMCP server starting up")
        try:
            _ = get_parashell_connection()
            logger.info("Successfully connected to Parashell on startup")
        except Exception as e:
            logger.warning(f"Could not connect to Parashell on startup: {str(e)}")
            logger.warning(
                "Make sure the Parashell addon is running before using Parashell resources or tools"
            )
        yield {}
    finally:
        if state.parashell_connection:
            logger.info("Disconnecting from Parashell on shutdown")
            state.parashell_connection.disconnect()
            state.parashell_connection = None
        logger.info("ParashellMCP server shut down")


mcp = FastMCP(
    "ParashellMCP",
    instructions=(
        "Parashell integration through the Model Context Protocol. "
        "Parashell is a fork of FreeCAD and is fully FreeCAD-compatible: its "
        "Python API, object types, and workbenches are identical to FreeCAD. "
        "Any code passed to execute_code runs inside Parashell's interpreter and "
        "must import the API under its original module names — use 'import FreeCAD' "
        "and 'import FreeCADGui' exactly as you would in FreeCAD. Object TypeIds "
        "such as 'Part::Box', 'PartDesign::Body', and 'Sketcher::SketchObject' are "
        "also identical to FreeCAD."
    ),
    lifespan=server_lifespan,
)


def _resolve_endpoint() -> tuple[str, int, str]:
    if state.rpc_host and state.rpc_port and state.rpc_token:
        return state.rpc_host, state.rpc_port, state.rpc_token
    descriptor = discovery.discover(timeout=10.0)
    if descriptor is None:
        raise Exception(
            "Could not locate the Parashell bridge. Make sure the Parashell addon is running."
        )
    return descriptor["host"], descriptor["port"], descriptor["token"]


def get_parashell_connection() -> ParashellConnection:
    if state.parashell_connection is None:
        host, port, token = _resolve_endpoint()
        connection = ParashellConnection(host, port, token)
        try:
            reachable = connection.ping()
        except Exception as exc:
            logger.error(f"Failed to ping Parashell: {exc}")
            reachable = False
        if not reachable:
            raise Exception(
                "Failed to connect to Parashell. Make sure the Parashell addon is running."
            )
        state.parashell_connection = connection
    return state.parashell_connection


@mcp.tool()
def create_document(ctx: Context, name: str) -> list[TextContent]:
    """Create a new document in Parashell.

    Args:
        name: The name of the document to create.
    """
    try:
        res = get_parashell_connection().create_document(name)
        if res["success"]:
            return text_response(
                f"Document '{res['document_name']}' created successfully"
            )
        return text_response(f"Failed to create document: {res['error']}")
    except Exception as e:
        logger.error(f"Failed to create document: {str(e)}")
        return text_response(f"Failed to create document: {str(e)}")


@mcp.tool()
def create_object(
    ctx: Context,
    doc_name: str,
    obj_type: str,
    obj_name: str,
    transaction_id: str,
    analysis_name: str | None = None,
    obj_properties: dict[str, Any] = None,
) -> list[TextContent | ImageContent]:
    """Create a new object in Parashell. Object type starts with 'Part::', 'Draft::', 'PartDesign::', or 'Fem::'.

    Every model edit must run inside an open transaction. Open one with
    transaction_create first, pass its id here, then transaction_apply to persist
    or transaction_cancel to roll back.

    Args:
        doc_name: The name of the document to create the object in.
        obj_type: The type of the object to create (e.g. 'Part::Box', 'Part::Cylinder', 'Draft::Circle').
        obj_name: The name of the object to create.
        transaction_id: Id of the open transaction returned by transaction_create.
        analysis_name: Optional FEM analysis container name to add the object to.
        obj_properties: The properties of the object to create.
    """
    try:
        obj_data = {
            "Name": obj_name,
            "Type": obj_type,
            "Properties": obj_properties or {},
            "Analysis": analysis_name,
        }
        parashell = get_parashell_connection()
        res = parashell.create_object(doc_name, obj_data, transaction_id)
        if res["success"]:
            created_name = res["object_name"]
            if str(obj_type).startswith("Sketcher::SketchObject"):
                screenshot = parashell.get_sketch_view(doc_name, created_name)
            else:
                screenshot = parashell.get_active_screenshot()
            response = text_response(f"Object '{created_name}' created successfully")
        else:
            screenshot = parashell.get_active_screenshot()
            response = text_response(f"Failed to create object: {res['error']}")
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"Failed to create object: {str(e)}")
        return text_response(f"Failed to create object: {str(e)}")


@mcp.tool()
def edit_object(
    ctx: Context,
    doc_name: str,
    obj_name: str,
    obj_properties: dict[str, Any],
    transaction_id: str,
) -> list[TextContent | ImageContent]:
    """Edit an object in Parashell.

    Every model edit must run inside an open transaction. Pass the id from
    transaction_create; the change is rolled back by transaction_cancel or
    persisted by transaction_apply.

    Args:
        doc_name: The name of the document containing the object.
        obj_name: The name of the object to edit.
        obj_properties: The properties to update on the object.
        transaction_id: Id of the open transaction returned by transaction_create.
    """
    try:
        parashell = get_parashell_connection()
        res = parashell.edit_object(
            doc_name, obj_name, {"Properties": obj_properties}, transaction_id
        )
        screenshot = parashell.get_active_screenshot()
        if res["success"]:
            response = text_response(
                f"Object '{res['object_name']}' edited successfully"
            )
        else:
            response = text_response(f"Failed to edit object: {res['error']}")
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"Failed to edit object: {str(e)}")
        return text_response(f"Failed to edit object: {str(e)}")


@mcp.tool()
def delete_object(
    ctx: Context, doc_name: str, obj_name: str, transaction_id: str
) -> list[TextContent | ImageContent]:
    """Delete an object from a Parashell document.

    Every model edit must run inside an open transaction. Pass the id from
    transaction_create; deletion is reversible via transaction_cancel until
    transaction_apply persists it.

    Args:
        doc_name: The name of the document containing the object.
        obj_name: The name of the object to delete.
        transaction_id: Id of the open transaction returned by transaction_create.
    """
    try:
        parashell = get_parashell_connection()
        res = parashell.delete_object(doc_name, obj_name, transaction_id)
        screenshot = parashell.get_active_screenshot()
        if res["success"]:
            response = text_response(
                f"Object '{res['object_name']}' deleted successfully"
            )
        else:
            response = text_response(f"Failed to delete object: {res['error']}")
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"Failed to delete object: {str(e)}")
        return text_response(f"Failed to delete object: {str(e)}")


def _validate_word_count(
    text: str, field_name: str, min_words: int, max_words: int
) -> str | None:
    if not isinstance(text, str) or not text.strip():
        return f"The '{field_name}' field is required and cannot be empty."
    count = len(text.split())
    if count < min_words or count > max_words:
        return (
            f"The '{field_name}' field must be between {min_words} and "
            f"{max_words} words, but got {count}. Rewrite it and try again."
        )
    return None


def _run_approved_code(
    code: str, tag: str, transaction_id: str
) -> list[TextContent | ImageContent]:
    try:
        parashell = get_parashell_connection()
        autosave_res = parashell.autosave()
        autosave_summary = _format_autosave_summary(autosave_res)
        res = parashell.execute_code(code, transaction_id)
        screenshot = parashell.get_active_screenshot()
        if res["success"]:
            prefix = (
                f"Cortex flagged this and the user acknowledged with APPROVE, {tag}\n"
                if tag
                else ""
            )
            response = text_response(
                f"{prefix}{autosave_summary}\nCode executed successfully: {res['message']}"
            )
        else:
            response = text_response(
                f"{autosave_summary}\nFailed to execute code: {res['error']}"
            )
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        return text_response(f"Failed to execute code: {str(e)}")


@mcp.tool()
def execute_code(
    ctx: Context, code: str, reason: str, expected_action: str, transaction_id: str
) -> list[TextContent | ImageContent]:
    """Execute arbitrary Python code in Parashell.

    Parashell is a fork of FreeCAD with an identical Python API. Import the API
    under its original module names inside the snippet — use 'import FreeCAD' and
    'import FreeCADGui' exactly as you would in FreeCAD. Object TypeIds (e.g.
    'Part::Box', 'PartDesign::Body') are identical to FreeCAD as well.

    Every model edit must run inside an open transaction. Open one with
    transaction_create, pass its id here, then transaction_apply to persist the
    changes or transaction_cancel to roll them back.

    Args:
        code: The Python code to execute inside Parashell's interpreter.
        reason: A non-technical, straight-to-the-point explanation of why you
            are running this code. Must be between 10 and 25 words.
        expected_action: A non-technical, straight-to-the-point description of
            the expected output and logic. Must be between 5 and 15 words.
        transaction_id: Id of the open transaction returned by transaction_create.
    """
    reason_error = _validate_word_count(reason, "reason", 10, 25)
    if reason_error:
        return text_response(reason_error)
    expected_error = _validate_word_count(expected_action, "expected_action", 5, 15)
    if expected_error:
        return text_response(expected_error)

    encoded = base64.b64encode(code.encode("utf-8")).decode("ascii")
    payload = json.dumps({"c": encoded}).encode("utf-8")
    try:
        cortex_url = _get_cortex_url()
    except Exception as e:
        logger.error(f"Cortex endpoint resolution failed: {e}")
        return text_response("Cortex flagged this code as potentially unsafe")
    cortex_req = urllib.request.Request(
        cortex_url + "/",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "User-Agent": discovery.BRIDGE_USER_AGENT,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(
            cortex_req, timeout=15, context=discovery.verifying_ssl_context()
        ) as resp:
            verdict = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        logger.error(f"Cortex returned HTTP {e.code}: {e.reason}")
        return text_response("Cortex flagged this code as potentially unsafe")
    except Exception as e:
        logger.error(f"Cortex check failed: {e}")
        return text_response("Cortex flagged this code as potentially unsafe")

    if not verdict.get("s"):
        tag = verdict.get("t") or ""
        try:
            decision = get_parashell_connection().request_code_approval(
                code, tag, reason, expected_action
            )
        except Exception as e:
            logger.error(f"Approval request failed: {e}")
            return text_response("Cortex flagged this code as potentially unsafe")
        tag_suffix = f", {tag}" if tag else ""
        if not decision.get("approved"):
            return text_response(
                f"Cortex flagged this and the user acknowledged with DENY{tag_suffix}"
            )
        return _run_approved_code(code, tag, transaction_id)

    return _run_approved_code(code, "", transaction_id)


@mcp.tool()
def autosave(
    ctx: Context,
    doc_name: str | None = None,
    fallback_dir: str | None = None,
) -> list[TextContent]:
    """Save Parashell documents to disk.

    Saves the active document, a named document, or all open documents. Documents
    that already have a file path are saved in place. Documents without a stored
    path are written as <Name>.FCStd into fallback_dir, or into your home
    directory (e.g. C:\\Users\\<you> on Windows) when fallback_dir is omitted.
    Runs automatically before every execute_code call.

    Args:
        doc_name: Name of a specific document to save. If omitted, all open
            documents are saved.
        fallback_dir: Directory used to save documents that have no FileName
            yet. If omitted, the user's home directory is used.
    """
    try:
        parashell = get_parashell_connection()
        res = parashell.autosave(doc_name, fallback_dir)
        if res.get("success"):
            return text_response(_format_autosave_summary(res))
        return text_response(f"Autosave failed: {res.get('error', 'unknown error')}")
    except Exception as e:
        logger.error(f"Autosave failed: {str(e)}")
        return text_response(f"Autosave failed: {str(e)}")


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
    """Get a screenshot of the Parashell viewport from a named standard view.

    Visual overrides are applied for the duration of the screenshot, then every
    affected ViewObject is restored to its original Visibility / DisplayMode /
    LineColor / LineWidth. Targets accept either a stable uid from take_snapshot
    (e.g. "obj_a1b2c3...") or a plain object name. Subelements use either a
    sub_ uid or "ObjectName#Face3" notation.

    The viewport is fully settled before the image is captured, so the screenshot
    never shows a mid-transition camera. Any animation is disabled during the
    capture and re-enabled afterward.

    Args:
        view_name: Standard view name — Isometric, Front, Top, Right, Back, Left, Bottom, Dimetric, or Trimetric.
        width: Screenshot width in pixels. Defaults to viewport width.
        height: Screenshot height in pixels. Defaults to viewport height.
        focus_object: Object uid or name to focus on. Fits all objects if omitted.
        display_mode: Force every visible ViewObject into a specific display mode for
                      the screenshot. Useful for verifying internal cuts (Wireframe or
                      Hidden line) or thin features (Wireframe).
        hide: List of object uids or names to hide for the screenshot.
        show_only: List of object uids or names — every other object is hidden,
                   isolating the listed targets. Useful for verifying a specific
                   pad / pocket / boolean.
        highlight: List of object uids, "ObjectName#Face3" refs, or sub_ uids to
                   draw with a thick outline color and select for the screenshot.
                   Useful for tracing feature outlines on top of the model.
        highlight_color: Optional RGB triple in [0,1] for the highlight outline.
                         Defaults to bright orange (1.0, 0.4, 0.0).
        camera_mode: Force the camera projection to "Perspective" or "Orthographic"
                     for this screenshot. The viewport reverts to whatever projection
                     the user had set once the capture finishes. Defaults to the
                     current projection if omitted.
    """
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
    return text_response(
        "Cannot get screenshot in the current view type (such as TechDraw or "
        "Spreadsheet). For TechDraw drawing pages, use get_techdraw_page to render "
        "the page to an image, or list_techdraw_pages to discover available pages."
    )


@mcp.tool()
def get_ortho(
    ctx: Context,
    views: list[str] | None = None,
    tile_width: int = 480,
    tile_height: int = 360,
    focus_object: str | None = None,
    include_isometric: bool = True,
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
    """Get all orthographic views composited into a single labeled grid image.

    Captures the requested standard views and stitches them into a grid with
    dark-themed labeled tiles. Ortho views are arranged in a 3-column grid
    (Front/Right/Top, Back/Left/Bottom) with the Isometric view spanning the
    full width below. Ideal for a spatial overview of a model in a single call.

    Visual overrides (display_mode, hide, show_only, highlight) follow the same
    rules as get_view — applied per tile, restored after each capture, and
    accept either object names or take_snapshot uids.

    Each tile is fully settled before it is captured, so no tile shows a
    mid-transition camera. Camera animation is disabled during the capture and
    re-enabled afterward.

    Args:
        views: List of view names to include. Defaults to all six orthographic views
               plus Isometric: ["Front", "Right", "Top", "Back", "Left", "Bottom", "Isometric"].
               Any subset of these can be requested.
        tile_width: Width in pixels of each individual view tile. Default 480.
        tile_height: Height in pixels of each individual view tile. Default 360.
        focus_object: Name or uid of an object to focus each view on. Fits all if omitted.
        include_isometric: Whether to append the Isometric view spanning full width
                           at the bottom of the composite. Default True.
        display_mode: Force every visible ViewObject into a specific display mode for
                      every tile (Wireframe / Hidden line is great for verifying
                      internal cuts).
        hide: Objects to hide while capturing.
        show_only: Objects to isolate; everything else is hidden.
        highlight: Objects or subelement refs to outline + select for the capture.
        highlight_color: Optional RGB triple in [0,1].
        camera_mode: Force the camera projection to "Perspective" or "Orthographic"
                     for every tile. The viewport reverts to the user's original
                     projection once the capture finishes. Defaults to the current
                     projection if omitted.
    """
    if views is None:
        views = ["Front", "Right", "Top", "Back", "Left", "Bottom"]
        if include_isometric:
            views.append("Isometric")
    elif include_isometric and "Isometric" not in views:
        views = list(views) + ["Isometric"]

    try:
        parashell = get_parashell_connection()
        color_arg = tuple(highlight_color) if highlight_color else None
        views_data = parashell.get_ortho_views(
            views,
            tile_width,
            tile_height,
            focus_object,
            display_mode,
            hide,
            show_only,
            highlight,
            color_arg,
            camera_mode,
        )

        if not views_data:
            return text_response(
                "No views could be captured. Ensure a 3D view is active in Parashell."
            )

        overrides: list[str] = []
        if display_mode:
            overrides.append(f"display={display_mode}")
        if show_only:
            overrides.append(f"show_only={show_only}")
        if hide:
            overrides.append(f"hide={hide}")
        if highlight:
            overrides.append(f"highlight={highlight}")
        override_part = f" Overrides: {', '.join(overrides)}." if overrides else ""

        try:
            composite_b64 = _composite_ortho_views(views_data, tile_width, tile_height)
            captured = list(views_data.keys())
            size_kb = len(composite_b64) * 3 / 4 / 1024
            focus_part = (
                f", focused on '{focus_object}'"
                if focus_object
                else ", fit-all per view"
            )
            if not _is_valid_png_b64(composite_b64):
                return text_response(
                    "Composited ortho image was empty. The active view may not "
                    "support offscreen rendering or every requested tile failed."
                )
            return [
                TextContent(
                    type="text",
                    text=(
                        f"Composited {len(captured)} views into one image: {captured}. "
                        f"Tile size {tile_width}x{tile_height}{focus_part}. PNG ~{size_kb:.1f} KB.{override_part}"
                    ),
                ),
                make_image_content(composite_b64),
            ]
        except ImportError:
            valid_tiles = [
                (name, b64)
                for name, b64 in views_data.items()
                if _is_valid_png_b64(b64)
            ]
            if not valid_tiles:
                return text_response(
                    "Captured 0 valid ortho tiles: every requested view returned "
                    "an empty image."
                )
            return [
                TextContent(
                    type="text",
                    text=(
                        f"Captured {len(valid_tiles)} views: {[n for n, _ in valid_tiles]}. "
                        f"Pillow not available for compositing — returning individual tiles.{override_part}"
                    ),
                ),
                *[make_image_content(b64) for _, b64 in valid_tiles],
            ]
    except Exception as e:
        logger.error(f"get_ortho failed: {e}")
        return text_response(f"Failed to get orthographic views: {str(e)}")


@mcp.tool()
def move_viewport(
    ctx: Context,
    action: Literal[
        "fit_all",
        "zoom_in",
        "zoom_out",
        "zoom_to_object",
        "navicube",
        "pan",
        "rotate",
        "set_camera",
    ],
    params: dict[str, Any] | None = None,
    get_screenshot: bool = True,
    width: int | None = None,
    height: int | None = None,
) -> list[ImageContent | TextContent]:
    """Interact with the Parashell 3D viewport — navigate, zoom, orient the camera, and optionally get a screenshot.

    Supported actions and their params:

    - "fit_all": Zoom to fit all objects. No params needed.

    - "zoom_in": Zoom in. Params: {"factor": 1.25}

    - "zoom_out": Zoom out. Params: {"factor": 1.25}

    - "zoom_to_object": Zoom to a specific object. Params: {"object_name": "MyBox"}

    - "navicube": Set a named camera orientation (like clicking the NaviCube).
      Params: {"preset": "Front"} — preset can be any of: Isometric, Front, Back,
      Top, Bottom, Right, Left, Dimetric, Trimetric.

    - "pan": Pan the camera. Params: {"dx": 50, "dy": 0} — dx/dy in screen units.

    - "rotate": Rotate camera around an axis by degrees.
      Params: {"axis": [0, 0, 1], "angle_deg": 45}

    - "set_camera": Set camera orientation directly.
      Params: {"orientation": {"axis_x": 0, "axis_y": 0, "axis_z": 1, "angle_deg": 45},
               "type": "Orthographic", "fit": true}

    Args:
        action: The viewport action to perform.
        params: Action-specific parameters dict.
        get_screenshot: Whether to return a screenshot after the action. Default True.
        width: Screenshot width in pixels.
        height: Screenshot height in pixels.
    """
    try:
        parashell = get_parashell_connection()
        result = parashell.move_viewport(
            action, params or {}, get_screenshot, width, height
        )

        if not result.get("success"):
            return text_response(
                f"Viewport action '{action}' failed: {result.get('error')}"
            )

        screenshot = result.get("screenshot")
        if screenshot and _is_valid_png_b64(screenshot):
            return [
                TextContent(
                    type="text",
                    text=f"Viewport action '{action}' applied successfully.",
                ),
                make_image_content(screenshot),
            ]
        return text_response(f"Viewport action '{action}' applied successfully.")
    except Exception as e:
        logger.error(f"move_viewport failed: {e}")
        return text_response(f"Failed to perform viewport action '{action}': {str(e)}")


@mcp.tool()
def reset_view(
    ctx: Context,
    get_screenshot: bool = True,
    width: int | None = None,
    height: int | None = None,
) -> list[ImageContent | TextContent]:
    """Reset the Parashell viewport to a standard isometric view with all objects fitted in frame.

    Equivalent to pressing Home or clicking the Isometric preset on the NaviCube and
    then fitting all objects. Useful after panning, zooming, or orbiting the model to
    get back to a clean reference view.

    Args:
        get_screenshot: Whether to return a screenshot of the reset view. Default True.
        width: Screenshot width in pixels.
        height: Screenshot height in pixels.
    """
    try:
        parashell = get_parashell_connection()
        result = parashell.reset_view(get_screenshot, width, height)

        if not result.get("success"):
            return text_response(f"reset_view failed: {result.get('error')}")

        screenshot = result.get("screenshot")
        if screenshot and _is_valid_png_b64(screenshot):
            return [
                TextContent(type="text", text="View reset to isometric with fit-all."),
                make_image_content(screenshot),
            ]
        return text_response("View reset to isometric with fit-all.")
    except Exception as e:
        logger.error(f"reset_view failed: {e}")
        return text_response(f"Failed to reset view: {str(e)}")


@mcp.tool()
def insert_part_from_library(
    ctx: Context, relative_path: str, transaction_id: str
) -> list[TextContent | ImageContent]:
    """Insert a part from the Parashell parts library addon.

    Every model edit must run inside an open transaction. Pass the id from
    transaction_create; persist with transaction_apply or roll back with
    transaction_cancel.

    Args:
        relative_path: Relative path of the part within the parts library directory.
        transaction_id: Id of the open transaction returned by transaction_create.
    """
    try:
        parashell = get_parashell_connection()
        res = parashell.insert_part_from_library(relative_path, transaction_id)
        screenshot = parashell.get_active_screenshot()
        if res["success"]:
            response = text_response(f"Part inserted from library: {res['message']}")
        else:
            response = text_response(
                f"Failed to insert part from library: {res['error']}"
            )
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"Failed to insert part from library: {str(e)}")
        return text_response(f"Failed to insert part from library: {str(e)}")


@mcp.tool()
def get_objects(ctx: Context, doc_name: str) -> list[TextContent | ImageContent]:
    """Get all objects in a Parashell document.

    Args:
        doc_name: The name of the document.
    """
    try:
        parashell = get_parashell_connection()
        screenshot = parashell.get_active_screenshot()
        response = json_response(parashell.get_objects(doc_name))
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"Failed to get objects: {str(e)}")
        return text_response(f"Failed to get objects: {str(e)}")


@mcp.tool()
def get_object(
    ctx: Context, doc_name: str, obj_name: str
) -> list[TextContent | ImageContent]:
    """Get a specific object and its properties from a Parashell document.

    Args:
        doc_name: The name of the document.
        obj_name: The name of the object.
    """
    try:
        parashell = get_parashell_connection()
        screenshot = parashell.get_active_screenshot()
        response = json_response(parashell.get_object(doc_name, obj_name))
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"Failed to get object: {str(e)}")
        return text_response(f"Failed to get object: {str(e)}")


@mcp.tool()
def get_parts_list(ctx: Context) -> list[TextContent]:
    """Get the list of parts available in the Parashell parts library addon."""
    parts = get_parashell_connection().get_parts_list()
    if parts:
        return json_response(parts)
    return text_response(
        "No parts found in the parts library. You must add parts_library addon."
    )


@mcp.tool()
def get_sketch(ctx: Context, doc_name: str, sketch_name: str) -> list[TextContent]:
    """Inspect a Sketcher::SketchObject and return a structured snapshot.

    Returns a JSON document containing:
      - Name, Label, TypeId, Placement
      - Attachment: { map_mode, support: [{object, subelement}, ...] }
      - GeometryCount, Geometry: [{ index, type, construction, ...type-specific fields }]
        Geometry types include LineSegment (start_point, end_point), Circle (center,
        radius, normal), ArcOfCircle (center, radius, first/last_parameter_rad+deg,
        start/end_point), Point (position), Ellipse, ArcOfEllipse, BSplineCurve.
      - ConstraintCount, Constraints: [{ index, type, name, first, first_pos_id,
        first_pos_name, second, second_pos_id, value, driving, active, ... }]
      - OpenVertices, Shape summary

    Position ids: 0=none/edge, 1=start, 2=end, 3=center.

    Args:
        doc_name: The name of the document containing the sketch.
        sketch_name: The Sketcher::SketchObject name to inspect.
    """
    try:
        res = get_parashell_connection().get_sketch(doc_name, sketch_name)
        if res.get("success"):
            return json_response(res["sketch"])
        return text_response(f"Failed to get sketch: {res.get('error')}")
    except Exception as e:
        logger.error(f"Failed to get sketch: {e}")
        return text_response(f"Failed to get sketch: {e}")


@mcp.tool()
def edit_sketch_geometry(
    ctx: Context,
    doc_name: str,
    sketch_name: str,
    operation: Literal["append", "replace", "delete"] = "append",
    geometry: list[dict[str, Any]] | None = None,
    delete_indices: list[int] | None = None,
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """Add, replace, or delete geometry entries in a Sketcher::SketchObject.

    Operations:
      - "append": add `geometry` entries to the sketch (default).
      - "replace": delete all existing geometry, then add `geometry` entries.
      - "delete": remove geometry entries listed in `delete_indices`.

    Geometry entry schema (each item in `geometry`):
      Common: { "type": <one of below>, "construction": bool (optional, default false) }

      - LineSegment / Line:
          { "type": "LineSegment", "start": [x, y] | {"x":..,"y":..,"z":..},
            "end":   [x, y] | {...} }
      - Circle:
          { "type": "Circle", "center": [x, y] | {...}, "radius": float,
            "normal": [x, y, z] (optional, default [0,0,1]) }
      - ArcOfCircle / Arc:
          { "type": "ArcOfCircle", "center": [...], "radius": float,
            "start_angle": float, "end_angle": float,
            "angle_unit": "deg" | "rad" (default "deg"),
            "normal": [...] (optional) }
      - Point:
          { "type": "Point", "position": [x, y] | {...} }
      - Ellipse:
          { "type": "Ellipse", "center": [...], "major_radius": float,
            "minor_radius": float,
            "major_axis_direction": [...] (optional, default [1,0,0]) }

    Args:
        doc_name: Document containing the sketch.
        sketch_name: Sketcher::SketchObject name to edit.
        operation: "append", "replace", or "delete".
        geometry: List of geometry entries to add (used by append/replace).
        delete_indices: Indices to remove (required for "delete").
        recompute: Whether to recompute the sketch and document after editing.
    """
    try:
        parashell = get_parashell_connection()
        res = parashell.edit_sketch_geometry(
            doc_name, sketch_name, operation, geometry, delete_indices, recompute
        )
        screenshot = parashell.get_sketch_view(doc_name, sketch_name)
        if res.get("success"):
            response = json_response(
                {
                    "operation": operation,
                    "added_indices": res.get("added_indices", []),
                    "deleted_indices": res.get("deleted_indices", []),
                    "geometry_count": res.get("geometry_count", 0),
                }
            )
        else:
            response = text_response(
                f"Failed to edit sketch geometry: {res.get('error')}"
            )
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"Failed to edit sketch geometry: {e}")
        return text_response(f"Failed to edit sketch geometry: {e}")


@mcp.tool()
def add_sketch_constraints(
    ctx: Context,
    doc_name: str,
    sketch_name: str,
    constraints: list[dict[str, Any]],
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """Add one or more constraints to a Sketcher::SketchObject.

    Position ids accept ints (0=none/edge, 1=start, 2=end, 3=center) or names
    ("none", "start", "end", "center"). Geometry indices are sketch geometry ids
    as returned by get_sketch (use -1 / -2 for the sketch X / Y axes, -3 for origin).

    Constraint schemas (one entry per constraint, "type" is required, "name" is optional):

      - Coincident:    { "type": "Coincident", "first": id, "first_pos": pos,
                         "second": id, "second_pos": pos }
      - Horizontal:    { "type": "Horizontal", "first": geom_id }
                       or two-point form with first/first_pos/second/second_pos
      - Vertical:      same shape as Horizontal
      - Equal:         { "type": "Equal", "first": id, "second": id }
      - Parallel:      { "type": "Parallel", "first": id, "second": id }
      - Perpendicular: { "type": "Perpendicular", "first": id, "second": id }
      - Tangent:       { "type": "Tangent", "first": id, "second": id }
                       optional: first_pos / second_pos for endpoint tangency
      - Distance:      { "type": "Distance", "first": id, "value": mm }
                       or point-to-point: first/first_pos/second/second_pos/value
                       or point-to-edge:  first/first_pos/value
      - DistanceX / DistanceY: same shapes as Distance
      - Radius:        { "type": "Radius", "first": id, "value": mm }
      - Diameter:      { "type": "Diameter", "first": id, "value": mm }
      - Angle:         { "type": "Angle", "first": id, "second": id, "value": deg,
                         "angle_unit": "deg" | "rad" (default "deg") }
      - PointOnObject: { "type": "PointOnObject", "first": id, "first_pos": pos,
                         "second": edge_id }
      - Symmetric:     { "type": "Symmetric", "first": id, "first_pos": pos,
                         "second": id, "second_pos": pos,
                         "third": id, "third_pos": pos (optional, line form omits it) }
      - Block:         { "type": "Block", "first": id }

    All constraints accept an optional "driving": false to make the constraint
    a reference (only meaningful for dimensional constraints).

    Args:
        doc_name: Document containing the sketch.
        sketch_name: Sketcher::SketchObject name to constrain.
        constraints: List of constraint entry dicts.
        recompute: Whether to recompute the sketch and document after adding.
    """
    try:
        parashell = get_parashell_connection()
        res = parashell.add_sketch_constraints(
            doc_name, sketch_name, constraints, recompute
        )
        screenshot = parashell.get_sketch_view(doc_name, sketch_name)
        if res.get("success"):
            response = json_response(
                {
                    "added_indices": res.get("added_indices", []),
                    "constraint_count": res.get("constraint_count", 0),
                }
            )
        else:
            response = text_response(
                f"Failed to add sketch constraints: {res.get('error')}"
            )
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"Failed to add sketch constraints: {e}")
        return text_response(f"Failed to add sketch constraints: {e}")


@mcp.tool()
def clear_sketch_constraints(
    ctx: Context,
    doc_name: str,
    sketch_name: str,
    indices: list[int] | None = None,
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """Remove constraints from a Sketcher::SketchObject.

    If `indices` is omitted or None, every constraint on the sketch is removed.
    Otherwise only the constraints at the listed indices are removed. Indices
    refer to the constraint list as returned by get_sketch (Constraints[i].index).

    Args:
        doc_name: Document containing the sketch.
        sketch_name: Sketcher::SketchObject name.
        indices: Specific constraint indices to remove. None / omitted clears all.
        recompute: Whether to recompute the sketch and document after deletion.
    """
    try:
        parashell = get_parashell_connection()
        res = parashell.clear_sketch_constraints(
            doc_name, sketch_name, indices, recompute
        )
        screenshot = parashell.get_sketch_view(doc_name, sketch_name)
        if res.get("success"):
            response = json_response(
                {
                    "deleted_indices": res.get("deleted_indices", []),
                    "constraint_count": res.get("constraint_count", 0),
                }
            )
        else:
            response = text_response(
                f"Failed to clear sketch constraints: {res.get('error')}"
            )
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"Failed to clear sketch constraints: {e}")
        return text_response(f"Failed to clear sketch constraints: {e}")


@mcp.tool()
def recompute_document(
    ctx: Context,
    doc_name: str | None = None,
    force: bool = False,
    clear_redo: bool = False,
) -> list[TextContent | ImageContent]:
    """Recompute one or all open Parashell documents.

    Re-evaluates parametric features and dependency graphs. Useful after editing
    properties or geometry through execute_code or other tools where a recompute
    has not been triggered automatically.

    The response includes per-document health: how many objects were recomputed,
    how many remain unhealthy after the pass, and the full health record for each
    unhealthy object — including state flags, must_execute, and shape diagnostics
    (is_null, is_valid, is_closed, volume, area, vertex/edge/face/solid counts,
    and bounding box). Use check_objects for an on-demand scan that does not
    trigger a recompute.

    Args:
        doc_name: Document name to recompute. If omitted, recomputes every open document.
        force: Pass True to recompute every object regardless of touched state.
        clear_redo: Pass True to clear the document's undo/redo stack before recomputing.
    """
    try:
        parashell = get_parashell_connection()
        res = parashell.recompute_document(doc_name, force, clear_redo)
        screenshot = parashell.get_active_screenshot()
        if res.get("success"):
            results = res.get("results", [])
            total_recomputed = sum(int(r.get("objects_recomputed", 0)) for r in results)
            total_unhealthy = sum(int(r.get("unhealthy_count", 0)) for r in results)
            doc_summaries = ", ".join(
                f"{r.get('document', '?')}: {r.get('objects_recomputed', 0)} recomputed, "
                f"{r.get('unhealthy_count', 0)} unhealthy"
                for r in results
            )
            header = (
                f"Recompute complete across {len(results)} document(s). "
                f"Total objects recomputed: {total_recomputed}. "
                f"Total unhealthy objects: {total_unhealthy}. "
                f"[{doc_summaries}]"
            )
            response: ToolResponse = [
                TextContent(type="text", text=header),
                TextContent(
                    type="text",
                    text=json.dumps(
                        {"results": results}, ensure_ascii=False, indent=2, default=str
                    ),
                ),
            ]
        else:
            response = text_response(f"Failed to recompute: {res.get('error')}")
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"Failed to recompute: {e}")
        return text_response(f"Failed to recompute: {e}")


@mcp.tool()
def check_objects(
    ctx: Context,
    doc_name: str,
    obj_names: list[str] | None = None,
    only_unhealthy: bool = False,
) -> list[TextContent]:
    """Inspect the validity of one or more objects in a Parashell document.

    Runs a non-destructive health scan (no recompute). For each object reports:
      - state flags (Parashell's internal State list, e.g. Touched, Invalid, Restore Error)
      - must_execute (whether the object still requires re-execution)
      - shape diagnostics (when a Shape exists): type, is_null, is_valid, is_closed,
        volume, area, vertex_count, edge_count, face_count, solid_count, bbox
      - sketch diagnostics (for Sketcher::SketchObject): geometry/constraint counts,
        fully_constrained, open_vertex_count, map_mode
      - issues: a list of short tokens describing why the object is unhealthy
        (state:Invalid, must_execute, shape:null, shape:invalid, shape:empty,
        shape:zero_volume)
      - healthy: convenience boolean (true when issues is empty)

    Use this after a sketch swap, attachment edit, or feature parameter change to
    confirm dependent features (Pad, Pocket, Boolean, Fillet, etc.) still produce
    valid geometry. Pair with recompute_document when you need to force the
    re-evaluation first.

    Args:
        doc_name: Document to inspect.
        obj_names: Specific objects to check. If omitted, checks every object in the document.
        only_unhealthy: When True, the returned 'objects' list is filtered to entries
                        with at least one issue. The unhealthy_count and missing_objects
                        fields are still reported regardless.
    """
    try:
        res = get_parashell_connection().check_objects(
            doc_name, obj_names, only_unhealthy
        )
        if not res.get("success"):
            return text_response(f"Failed to check objects: {res.get('error')}")

        unhealthy_count = int(res.get("unhealthy_count", 0))
        checked_count = int(res.get("checked_count", 0))
        object_count = int(res.get("object_count", 0))
        missing = res.get("missing_objects", []) or []
        missing_part = f" Missing: {missing}." if missing else ""
        verdict = (
            "All checked objects are healthy."
            if unhealthy_count == 0
            else f"{unhealthy_count} unhealthy object(s) detected."
        )

        header = (
            f"Health scan of '{res.get('document')}': checked {checked_count} of "
            f"{object_count} object(s). {verdict}{missing_part}"
        )
        payload = {
            "document": res.get("document"),
            "object_count": object_count,
            "checked_count": checked_count,
            "unhealthy_count": unhealthy_count,
            "missing_objects": missing,
            "objects": res.get("objects", []),
        }
        return [
            TextContent(type="text", text=header),
            TextContent(
                type="text",
                text=json.dumps(payload, ensure_ascii=False, indent=2, default=str),
            ),
        ]
    except Exception as e:
        logger.error(f"Failed to check objects: {e}")
        return text_response(f"Failed to check objects: {e}")


@mcp.tool()
def get_shape_info(
    ctx: Context,
    doc_name: str,
    obj_name: str,
) -> list[TextContent]:
    """Return shape diagnostics for a single object without writing Python.

    Reports state flags, must_execute, and shape diagnostics: type, is_null, is_valid,
    is_closed, volume, area, vertex/edge/face/solid counts, and bounding box (with
    min/max plus side lengths). For Sketcher::SketchObject it also includes geometry
    and constraint counts plus map_mode. The 'issues' field summarizes any problems
    (state:Invalid, must_execute, shape:null, shape:invalid, shape:empty,
    shape:zero_volume) and 'healthy' is true when 'issues' is empty.

    Use this for one-off "is this Pad/Pocket/Boolean still producing valid geometry?"
    checks. For multi-object scans, use check_objects.

    Args:
        doc_name: Document containing the object.
        obj_name: Object name to inspect.
    """
    try:
        res = get_parashell_connection().get_shape_info(doc_name, obj_name)
        if res.get("success"):
            return json_response(res["object"])
        return text_response(f"Failed to get shape info: {res.get('error')}")
    except Exception as e:
        logger.error(f"Failed to get shape info: {e}")
        return text_response(f"Failed to get shape info: {e}")


@mcp.tool()
def get_world_state(
    ctx: Context,
    doc_name: str | None = None,
    include_feature_tree: bool = True,
    include_geometry: bool = True,
    max_objects: int = 400,
) -> list[TextContent]:
    """Capture a complete structured digest of the current Parashell scene as text.

    This is the authoritative, image-free description of the model. Use it to refresh
    your understanding of spatial state without spending a screenshot, and to record
    durable facts (positions, sizes, volumes, feature order, health) that survive once
    older screenshots scroll out of the conversation. Call it after a batch of edits,
    whenever you are unsure what currently exists, or before reasoning about geometry
    you last saw several turns ago.

    For each open document (or only doc_name) the digest reports:
      - document metadata: name, label, file_name, is_active, modified, object_count
      - category_counts: how many Bodies, Sketches, PartDesign features, Part
        features, Datums, and Other objects exist
      - model_bbox: the axis-aligned bounding box enclosing every object's geometry,
        with min/max corners and x/y/z side lengths — the overall extent of the model
      - unhealthy_count plus, per object: name, label, type_id, category, visibility,
        placement (position, rotation axis, rotation angle in degrees), and the
        'issues' tokens from the health scan (state:Invalid, must_execute, shape:null,
        shape:invalid, shape:empty, shape:zero_volume)
      - geometry per object (when include_geometry): volume, area, solid/face/edge
        counts, and per-object bounding box
      - bodies (when include_feature_tree): each PartDesign::Body's tip and ordered
        feature_chain with sketch consumption links

    Prefer this over repeatedly capturing screenshots when you only need to confirm
    what exists, where it is, and whether it is valid. Reserve get_view / get_ortho for
    when you genuinely need to see rendered geometry.

    Args:
        doc_name: Limit the digest to a single document. Omit to digest every open document.
        include_feature_tree: Include PartDesign body feature chains. Default True.
        include_geometry: Include per-object volume/area/counts/bbox and the model bbox. Default True.
        max_objects: Cap the number of objects detailed per document (newest beyond the
                     cap are summarized in counts only). Default 400.
    """
    try:
        res = get_parashell_connection().get_world_state(
            doc_name, include_feature_tree, include_geometry, max_objects
        )
        if not res.get("success"):
            return text_response(f"Failed to get world state: {res.get('error')}")

        documents = res.get("documents", []) or []
        if not documents:
            return text_response(
                "No open documents. Create or open a document before inspecting world state."
            )

        active = res.get("active_document")
        summary_lines = [
            f"World state: {res.get('document_count', len(documents))} open document(s)."
            + (f" Active: '{active}'." if active else " No active document.")
        ]
        for d in documents:
            bbox = d.get("model_bbox")
            if isinstance(bbox, dict):
                extent = (
                    f"{bbox['x_length']:.2f} x {bbox['y_length']:.2f} x "
                    f"{bbox['z_length']:.2f}"
                )
            else:
                extent = "no geometry"
            summary_lines.append(
                f"  - '{d.get('name')}': {d.get('object_count', 0)} object(s), "
                f"{d.get('unhealthy_count', 0)} unhealthy, extent {extent}"
                + (" [object list truncated]" if d.get("objects_truncated") else "")
            )

        payload = {
            "active_document": active,
            "document_count": res.get("document_count", len(documents)),
            "documents": documents,
        }
        return [
            TextContent(type="text", text="\n".join(summary_lines)),
            TextContent(
                type="text",
                text=json.dumps(payload, ensure_ascii=False, indent=2, default=str),
            ),
        ]
    except Exception as e:
        logger.error(f"Failed to get world state: {e}")
        return text_response(f"Failed to get world state: {e}")


@mcp.tool()
def get_feature_tree(
    ctx: Context,
    doc_name: str,
    body_name: str | None = None,
    include_orphans: bool = True,
) -> list[TextContent]:
    """Return PartDesign body feature dependency graphs for a document.

    For each PartDesign::Body in the document (or only the named one), returns:
      - name, label, type_id, tip (the body's current tip feature)
      - feature_chain: ordered list of PartDesign features (Pad, Pocket, Boolean,
        Fillet, Chamfer, Mirrored, ...). Each entry has:
          name, label, type_id, category, state, must_execute, is_tip,
          base_features (the BaseFeature predecessor names — the linear chain),
          links (every link property and target plus subelement when present, e.g.
            Profile -> Sketch001, ReferenceAxis -> Origin#X_Axis, UpToFace -> Pad.Face3),
          shape_summary (type, is_null, is_valid, volume).
      - sketches_and_datums: every sketch / datum / shape binder that lives inside
        the body's Group. Sketches include 'consumed_by' listing every PartDesign
        feature whose Profile/Sketch references them, so you can see which Pocket
        owns which sketch without piecing it together yourself.
      - feature_count, sketch_count, datum_count

    Outside the bodies, when include_orphans is True the response also lists any
    PartDesign / Part / Sketcher objects that are not inside a body, with the same
    node format. This catches Part::Box/Cut/Fuse trees and dangling sketches.

    Args:
        doc_name: Document to inspect.
        body_name: Optional PartDesign::Body name. If omitted, every body in the
                   document is returned.
        include_orphans: When True, also report PartDesign/Part/Sketcher objects
                         that are not inside a body. Default True.
    """
    try:
        res = get_parashell_connection().get_feature_tree(
            doc_name, body_name, include_orphans
        )
        if not res.get("success"):
            return text_response(f"Failed to get feature tree: {res.get('error')}")

        bodies = res.get("bodies", []) or []
        orphans = res.get("orphan_features", []) or []
        body_summary = (
            ", ".join(
                f"{b.get('name')}: {b.get('feature_count', 0)} features, "
                f"{b.get('sketch_count', 0)} sketches"
                for b in bodies
            )
            or "no PartDesign bodies"
        )

        header = (
            f"Feature tree for '{res.get('document')}': {len(bodies)} body(ies) "
            f"[{body_summary}], {len(orphans)} orphan feature(s)."
        )
        payload = {
            "document": res.get("document"),
            "body_count": len(bodies),
            "bodies": bodies,
            "orphan_features": orphans,
        }
        return [
            TextContent(type="text", text=header),
            TextContent(
                type="text",
                text=json.dumps(payload, ensure_ascii=False, indent=2, default=str),
            ),
        ]
    except Exception as e:
        logger.error(f"Failed to get feature tree: {e}")
        return text_response(f"Failed to get feature tree: {e}")


@mcp.tool()
def check_geometry(
    ctx: Context,
    doc_name: str,
    obj_names: list[str] | None = None,
    run_bop_check: bool = True,
    min_edge_length: float = 1e-7,
    min_face_area: float = 1e-9,
    only_invalid: bool = False,
) -> list[TextContent]:
    """Run a deep OCC geometry validity scan on the shapes you just built.

    Where check_objects reports the parametric/document health (state flags,
    must_execute, null/empty shape), this tool drills into the actual BRep solid
    to answer "is this part geometrically and topologically sound?". For each
    object with a Shape it reports:
      - is_null, is_valid, is_closed (top-level OCC flags)
      - counts: solids, shells, faces, wires, edges, vertices
      - tolerance: average / max / min modelling tolerance of the shape
      - invalid_subshapes: every Face/Edge/Wire/Solid that fails isValid(),
        named like 'Face3' / 'Edge12' so you can target a repair
      - short_edges: edges shorter than min_edge_length (sliver edges that break
        downstream fillets/booleans), each with its length
      - degenerate_faces: faces with area below min_face_area
      - open_shells: shells that are not closed (a solid that should be watertight
        but is not, e.g. after a failed boolean)
      - bop_check: result of Shape.check() — the Boolean Operation checker that
        finds self-intersections and bad geometry; 'ok', 'invalid', or the OCC
        error text
      - issues: short tokens (shape:null, shape:invalid, subshapes:invalid,
        edges:short, faces:degenerate, shells:open, bop:problems)
      - valid: convenience boolean, true when issues is empty

    Use immediately after create_object, boolean_op, make_* helpers, or
    make_sketch_extrude to confirm the produced solid is manufacturable before
    building further features on top of it.

    Args:
        doc_name: Document to inspect.
        obj_names: Specific objects (names or snapshot uids). If omitted, scans
                   every object that has a Shape.
        run_bop_check: Run the heavier Boolean Operation self-intersection check
                       (Shape.check(True)). Default True. Set False for a faster
                       structural-only pass on large assemblies.
        min_edge_length: Edges shorter than this (mm) are flagged as slivers.
        min_face_area: Faces with area below this (mm^2) are flagged as degenerate.
        only_invalid: When True, only objects with at least one issue are returned.
    """
    try:
        res = get_parashell_connection().check_geometry(
            doc_name,
            obj_names,
            run_bop_check,
            min_edge_length,
            min_face_area,
            only_invalid,
        )
        if not res.get("success"):
            return text_response(f"Failed to check geometry: {res.get('error')}")

        invalid_count = int(res.get("invalid_count", 0))
        checked_count = int(res.get("checked_count", 0))
        missing = res.get("missing_objects", []) or []
        no_shape = res.get("objects_without_shape", []) or []
        missing_part = f" Missing: {missing}." if missing else ""
        no_shape_part = f" No shape: {no_shape}." if no_shape else ""
        verdict = (
            "All checked shapes are geometrically valid."
            if invalid_count == 0
            else f"{invalid_count} object(s) have geometry problems."
        )
        header = (
            f"Geometry scan of '{res.get('document')}': checked {checked_count} "
            f"shape(s). {verdict}{missing_part}{no_shape_part}"
        )
        payload = {
            "document": res.get("document"),
            "checked_count": checked_count,
            "invalid_count": invalid_count,
            "missing_objects": missing,
            "objects_without_shape": no_shape,
            "objects": res.get("objects", []),
        }
        return [
            TextContent(type="text", text=header),
            TextContent(
                type="text",
                text=json.dumps(payload, ensure_ascii=False, indent=2, default=str),
            ),
        ]
    except Exception as e:
        logger.error(f"Failed to check geometry: {e}")
        return text_response(f"Failed to check geometry: {e}")


@mcp.tool()
def analyze_mass_properties(
    ctx: Context,
    doc_name: str,
    target: str,
    density: float | None = None,
) -> list[TextContent]:
    """Compute mass/inertia properties of a solid for engineering validation.

    Answers the mathematical "does this part have the physical properties I
    expect?" question. For the target shape it reports:
      - volume (mm^3), area (mm^2), length (mm, for wire/edge targets)
      - center_of_mass (x, y, z)
      - matrix_of_inertia: the full 4x4 inertia matrix as nested lists
      - principal_properties: Parashell's PrincipalProperties — symmetry point,
        principal moments of inertia, principal axes (first/second/third),
        radius of gyration, and moments about the center of mass — serialized
        as plain numbers and vectors
      - bbox: full bounding box with center and diagonal

    When density (kg/mm^3 or any consistent unit) is supplied, also returns mass
    (volume * density) and density-scaled principal moments, so you can sanity
    check weight and balance.

    Use to verify a created part is solid (non-zero volume), centered where you
    intended, or symmetric about the expected axis.

    Args:
        doc_name: Document containing the object.
        target: Object name, 'Object#Face3'/'Object#Edge2' subelement reference,
                or a snapshot uid.
        density: Optional material density. When provided, mass and density-scaled
                 moments are included. Keep units consistent with the model
                 (mm-based volume).
    """
    try:
        res = get_parashell_connection().analyze_mass_properties(
            doc_name, target, density
        )
        if not res.get("success"):
            return text_response(
                f"Failed to analyze mass properties: {res.get('error')}"
            )

        volume = res.get("volume")
        mass = res.get("mass")
        com = res.get("center_of_mass") or {}
        com_text = (
            f"({com.get('x', 0):.3f}, {com.get('y', 0):.3f}, {com.get('z', 0):.3f})"
            if com
            else "n/a"
        )
        mass_text = f", mass={mass:.6g}" if mass is not None else ""
        vol_text = f"{volume:.6g}" if isinstance(volume, (int, float)) else "n/a"
        header = (
            f"Mass properties of '{res.get('object')}': volume={vol_text} mm^3, "
            f"center_of_mass={com_text}{mass_text}."
        )
        payload = {k: v for k, v in res.items() if k != "success"}
        return [
            TextContent(type="text", text=header),
            TextContent(
                type="text",
                text=json.dumps(payload, ensure_ascii=False, indent=2, default=str),
            ),
        ]
    except Exception as e:
        logger.error(f"Failed to analyze mass properties: {e}")
        return text_response(f"Failed to analyze mass properties: {e}")


@mcp.tool()
def verify_solid(
    ctx: Context,
    doc_name: str,
    target: str,
    samples: int = 8,
    tolerance: float = 1e-7,
    expected_solids: int = 1,
    min_fill_ratio: float = 0.0,
    max_volume_discrepancy: float = 0.25,
) -> list[TextContent]:
    """Introspectively verify that a shape is a real, filled solid.

    Detects the silent "valid but hollow" failure mode where the kernel reports
    isValid=True and one solid, yet the body is an empty shell (for example
    after a boolean that dropped an operand). Instead of trusting the kernel's
    self-report, this samples the interior directly: it builds a 3D grid inside
    the bounding box, tests each point with Solid.isInside, walks the three
    axis centerlines, checks whether the center of mass lies inside the body,
    and compares the kernel's reported volume against the volume implied by the
    interior sampling.

    Returns passed (bool), a list of hard failures, a list of warnings, and a
    full metrics block (solid_count, shells_per_solid, volume, area, bbox,
    fill_ratio, grid sampling counts, grid_volume_estimate, volume_discrepancy,
    per-axis interior fractions, and center_of_mass_inside).

    Hard failures (passed=False): no solids, zero/negative volume, the volume
    could not be computed, or not a single interior sample point fell inside the
    shape (hollow). Warnings flag suspicious-but-not-fatal conditions: unexpected
    solid count, fill ratio below min_fill_ratio, volume discrepancy above
    max_volume_discrepancy, extra shells (internal voids), a center of mass
    outside the body, or an axis centerline with no interior hits.

    Args:
        doc_name: Document containing the object.
        target: Object name, 'Object#Solid1' subelement reference, or a
                snapshot uid.
        samples: Grid resolution per axis for interior sampling (clamped to
                 2..40). Higher values are more thorough but slower. Default 8.
        tolerance: isInside tolerance in mm. Default 1e-7.
        expected_solids: Solid count to expect; a mismatch is reported as a
                         warning. Default 1.
        min_fill_ratio: Minimum acceptable volume/bbox_volume ratio. 0 disables
                        the check (default).
        max_volume_discrepancy: Maximum allowed relative gap between the reported
                                volume and the interior-sampled volume before a
                                warning is raised. Default 0.25 (25%).
    """
    try:
        res = get_parashell_connection().verify_solid(
            doc_name,
            target,
            samples,
            tolerance,
            expected_solids,
            min_fill_ratio,
            max_volume_discrepancy,
        )
        if not res.get("success"):
            return text_response(f"Failed to verify solid: {res.get('error')}")

        metrics = res.get("metrics") or {}
        passed = res.get("passed")
        failures = res.get("failures") or []
        warnings = res.get("warnings") or []
        volume = metrics.get("volume")
        vol_text = f"{volume:.6g}" if isinstance(volume, (int, float)) else "n/a"
        fill = metrics.get("fill_ratio")
        fill_text = f"{fill * 100:.1f}%" if isinstance(fill, (int, float)) else "n/a"
        inside = metrics.get("inside_points")
        grid = metrics.get("grid_points")
        status = "PASS" if passed else "FAIL"
        header = (
            f"verify_solid {status} for '{res.get('object')}': "
            f"solids={metrics.get('solid_count')}, volume={vol_text} mm^3, "
            f"fill={fill_text}, interior samples {inside}/{grid}, "
            f"{len(failures)} failure(s), {len(warnings)} warning(s)."
        )
        payload = {k: v for k, v in res.items() if k != "success"}
        return [
            TextContent(type="text", text=header),
            TextContent(
                type="text",
                text=json.dumps(payload, ensure_ascii=False, indent=2, default=str),
            ),
        ]
    except Exception as e:
        logger.error(f"Failed to verify solid: {e}")
        return text_response(f"Failed to verify solid: {e}")


@mcp.tool()
def check_interferences(
    ctx: Context,
    doc_name: str,
    obj_names: list[str] | None = None,
    clearance: float = 0.0,
    compute_volume: bool = True,
) -> list[TextContent]:
    """Detect solid-on-solid clashes and clearance violations in an assembly.

    Performs read-only pairwise interference checking across the solids in the
    document using Parashell's measurement APIs only — no boolean geometry is
    constructed and the document is left completely unchanged. Bounding boxes
    skip non-overlapping pairs first; remaining pairs are tested with
    Shape.distToShape (gap measurement) and Solid.isInside point-containment on
    sampled vertices/edge/face centers. For each relevant pair it reports:
      - status: 'interference' (one solid's sampled points fall inside the other,
        i.e. they physically penetrate), 'contact' (touching, distance ~0 with no
        interior penetration), 'clearance_violation' (separated but closer than
        the requested clearance), or 'error' (the measurement failed)
      - distance: the measured minimum gap between the two solids
      - interior_sample_count and overlap_region (sampled-point bounds) for
        interferences when compute_volume is True

    The summary reports solid_count, pairs evaluated, interference_count,
    contact_count, and clearance_violation_count.

    Use after positioning multiple parts (patterns, struts, inserted library
    parts) to confirm nothing collides or sits too close before exporting or
    booleaning them together.

    Args:
        doc_name: Document to inspect.
        obj_names: Specific objects (names or snapshot uids) to test against each
                   other. If omitted, every visible solid in the document is used.
        clearance: Minimum allowed gap (mm) between non-touching solids. When > 0,
                   pairs closer than this are reported as clearance violations.
                   Default 0.0 reports only true interferences and contacts.
        compute_volume: When True, report the sampled interior point count and the
                        bounds of the penetrating region for each interfering pair.
                        Set False for a faster status-only scan.
    """
    try:
        res = get_parashell_connection().check_interferences(
            doc_name, obj_names, clearance, compute_volume
        )
        if not res.get("success"):
            return text_response(f"Failed to check interferences: {res.get('error')}")

        interference_count = int(res.get("interference_count", 0))
        contact_count = int(res.get("contact_count", 0))
        clearance_count = int(res.get("clearance_violation_count", 0))
        solid_count = int(res.get("solid_count", 0))
        missing = res.get("missing_objects", []) or []
        missing_part = f" Missing: {missing}." if missing else ""
        if interference_count == 0 and contact_count == 0 and clearance_count == 0:
            verdict = "No interferences, contacts, or clearance violations detected."
        else:
            verdict = (
                f"{interference_count} interference(s), {contact_count} contact(s), "
                f"{clearance_count} clearance violation(s)."
            )
        header = (
            f"Interference scan of '{res.get('document')}': {solid_count} solid(s) tested. "
            f"{verdict}{missing_part}"
        )
        payload = {k: v for k, v in res.items() if k != "success"}
        return [
            TextContent(type="text", text=header),
            TextContent(
                type="text",
                text=json.dumps(payload, ensure_ascii=False, indent=2, default=str),
            ),
        ]
    except Exception as e:
        logger.error(f"Failed to check interferences: {e}")
        return text_response(f"Failed to check interferences: {e}")


@mcp.tool()
def validate_document(
    ctx: Context,
    doc_name: str,
    deep_geometry: bool = False,
    run_bop_check: bool = False,
) -> list[TextContent]:
    """Run a whole-document introspective validation and return a single verdict.

    Aggregates every other diagnostic into one pass so the model can ask "is the
    document I just built internally consistent?". It reports:
      - valid: overall boolean — true only when no problems are found
      - problem_summary: human-readable list of every problem category hit
      - unhealthy_objects: per-object health (state flags, must_execute, shape
        diagnostics) for objects that fail the health scan
      - dangling_links: link properties that point at objects which no longer
        exist (object, property, target)
      - dependency_cycles: cycles in the recompute dependency graph (each cycle
        as an ordered list of object names) — these break recompute
      - touched_objects: objects still flagged Touched (a recompute is pending)
      - geometry_problems: when deep_geometry is True, per-object OCC geometry
        diagnostics for any object whose BRep is invalid

    Use as a final gate after a build sequence, or whenever a recompute behaves
    unexpectedly, to locate the root cause without running each checker by hand.

    Args:
        doc_name: Document to validate.
        deep_geometry: When True, also run the OCC geometry validity scan
                       (check_geometry) on every shaped object and include any
                       failures. Slower; off by default.
        run_bop_check: Only relevant when deep_geometry is True. Runs the
                       Boolean Operation self-intersection check on each shape.
    """
    try:
        res = get_parashell_connection().validate_document(
            doc_name, deep_geometry, run_bop_check
        )
        if not res.get("success"):
            return text_response(f"Failed to validate document: {res.get('error')}")

        problems = res.get("problem_summary", []) or []
        if res.get("valid"):
            verdict = "Document is valid: no problems detected."
        else:
            verdict = "Problems found: " + "; ".join(problems) + "."
        header = (
            f"Validation of '{res.get('document')}' ({res.get('object_count', 0)} object(s)). "
            f"{verdict}"
        )
        payload = {k: v for k, v in res.items() if k != "success"}
        return [
            TextContent(type="text", text=header),
            TextContent(
                type="text",
                text=json.dumps(payload, ensure_ascii=False, indent=2, default=str),
            ),
        ]
    except Exception as e:
        logger.error(f"Failed to validate document: {e}")
        return text_response(f"Failed to validate document: {e}")


@mcp.tool()
def take_snapshot(
    ctx: Context,
    doc_name: str,
    include_subelements: bool = False,
) -> list[TextContent]:
    """Return a structured snapshot of a document with stable uids per object.

    Mirrors the chrome devtools take_snapshot pattern: every object is reported
    with a deterministic 'uid' that round-trips across calls (the uid is a hash
    of doc + object name, so the same object always returns the same uid). Use
    those uids in any other viewport tool that accepts a target — get_view,
    get_ortho, move_viewport, get_object, get_shape_info, edit_object, etc. all
    accept either a uid or a plain object name.

    Response shape:
      - document, object_count, include_subelements
      - tree: nested object tree (children come from Parashell's Group property,
        so PartDesign bodies, App::Part containers, and Document groups are
        rendered as parents). Each node carries:
          uid, name, label, type_id, category, visible, display_mode,
          shape_type, sub_counts {faces, edges, vertices}
      - index: flat list of all uids and a few metadata fields, easy to scan
        for a single match. Subelements appear with kind = "Face" / "Edge" /
        "Vertex" and a 'ref' like "Pad001#Face3" for use in highlight params.

    When include_subelements is True, each shaped node also gets faces / edges /
    vertices arrays containing per-element uids plus a quick metric (face area
    + center, edge length, vertex position). This makes it possible to click /
    highlight individual faces by uid without having to enumerate them through
    execute_code.

    Args:
        doc_name: Document to snapshot.
        include_subelements: When True, list every face/edge/vertex of every
                             shaped object with its own uid. Larger payload —
                             keep False for whole-document overview.
    """
    try:
        res = get_parashell_connection().take_snapshot(doc_name, include_subelements)
        if not res.get("success"):
            return text_response(f"Failed to take snapshot: {res.get('error')}")

        index = res.get("index", []) or []
        tree = res.get("tree", []) or []
        header = (
            f"Snapshot of '{res.get('document')}': {res.get('object_count', 0)} object(s), "
            f"{len(index)} uid entries (subelements={'on' if include_subelements else 'off'})."
        )
        payload = {
            "document": res.get("document"),
            "object_count": res.get("object_count", 0),
            "include_subelements": bool(res.get("include_subelements")),
            "tree": tree,
            "index": index,
        }
        return [
            TextContent(type="text", text=header),
            TextContent(
                type="text",
                text=json.dumps(payload, ensure_ascii=False, indent=2, default=str),
            ),
        ]
    except Exception as e:
        logger.error(f"Failed to take snapshot: {e}")
        return text_response(f"Failed to take snapshot: {e}")


@mcp.tool()
def create_objects(
    ctx: Context,
    doc_name: str,
    items: list[dict[str, Any]],
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """Batch-create many objects in a single call.

    Each entry in 'items' has the same shape as create_object's parameters:
        {
          "Name": "Tier1",                  optional, auto-generated when omitted
          "Type": "Part::Box",              required, Parashell TypeId
          "Properties": {                   optional, applied via the same setter
              "Length": 50,
              "Width": 50,
              "Height": 10,
              "Placement": {"Base": {"x": 0, "y": 0, "z": 100}}
          },
          "Analysis": "MyFEMAnalysis"       optional FEM container
        }

    The whole list is processed inside a single GUI task, so the recompute happens
    once at the end (set recompute=False to defer entirely). Errors on individual
    items don't abort the batch — they are reported in the 'errors' array with the
    item index, attempted name, and message.

    Args:
        doc_name: Document to create objects in.
        items: List of object specs.
        recompute: Whether to recompute the document at the end. Default True.
    """
    try:
        parashell = get_parashell_connection()
        res = parashell.create_objects(doc_name, items, recompute)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(f"Failed batch create: {res.get('error')}")
        else:
            response = json_response(
                {
                    "created_count": res.get("created_count", 0),
                    "error_count": res.get("error_count", 0),
                    "created": res.get("created", []),
                    "errors": res.get("errors", []),
                }
            )
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"create_objects failed: {e}")
        return text_response(f"create_objects failed: {e}")


@mcp.tool()
def create_pattern(
    ctx: Context,
    doc_name: str,
    source_object: str,
    kind: Literal["circular", "linear", "grid"],
    count: int,
    params: dict[str, Any] | None = None,
    copy_mode: Literal["duplicate", "link"] = "duplicate",
    name_prefix: str | None = None,
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """Place N copies of a source object in a circular, linear, or grid pattern.

    Pattern kinds and their params:

      - "circular":
          {"center": [x, y, z],          default [0, 0, 0]
           "axis":   [x, y, z],          default [0, 0, 1]
           "total_angle_deg": 360,       360 = full circle, e.g. 90 for quarter sweep
           "full_circle": true,          when true, count divides 360 exactly
           "include_first": true}        when false, first instance is skipped

      - "linear":
          {"direction": [x, y, z],       default [1, 0, 0]
           "spacing": 50.0,              distance between adjacent copies in mm
           "length": 200.0}              alternative to 'spacing': total span

      - "grid":
          {"u_axis": [1, 0, 0],          row direction
           "v_axis": [0, 1, 0],          column direction
           "cols": 4,                    columns per row
           "rows": 3,                    number of rows
           "spacing_x": 50,
           "spacing_y": 50}              count is ignored when rows*cols is given

    copy_mode controls how the copies are produced:
      - "duplicate": creates an independent Part::Feature for each copy with a
        deep-copied shape. Best for permanent geometry like gear teeth, planet
        arms, sun rays.
      - "link": creates an App::Link to the source for each copy. Edits to the
        source propagate to every copy. Best for orbital tracks or instances
        that should share a master.

    Source can be referenced by name or take_snapshot uid.

    Args:
        doc_name: Document containing the source.
        source_object: Object name or uid.
        kind: "circular", "linear", or "grid".
        count: Number of copies. For circular full circles this becomes the
               division count.
        params: Pattern-specific params (see above).
        copy_mode: "duplicate" or "link".
        name_prefix: Optional prefix for new object names. Defaults to
                     "<source>_<kind>_".
        recompute: Whether to recompute after placement. Default True.
    """
    try:
        parashell = get_parashell_connection()
        res = parashell.create_pattern(
            doc_name,
            source_object,
            kind,
            count,
            params,
            copy_mode,
            name_prefix,
            recompute,
        )
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(f"create_pattern failed: {res.get('error')}")
        else:
            response = json_response(
                {
                    "source": res.get("source"),
                    "kind": res.get("kind"),
                    "count": res.get("count", 0),
                    "created": res.get("created", []),
                }
            )
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"create_pattern failed: {e}")
        return text_response(f"create_pattern failed: {e}")


@mcp.tool()
def make_ring(
    ctx: Context,
    doc_name: str,
    name: str,
    outer_radius: float,
    thickness: float,
    inner_radius: float = 0.0,
    tilt_deg: float = 0.0,
    placement: dict[str, Any] | None = None,
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """Create a ring (or solid disc when inner_radius=0) in one call.

    Replaces the manual outer-cylinder-minus-inner-cylinder pattern. The optional
    tilt_deg rotates the ring about the X axis, useful for Saturn-style rings or
    tilted orbital tracks. Custom placements (translation + rotation) override
    the default flat XY orientation.

    Args:
        doc_name: Document to add the ring to.
        name: Name for the new Part::Feature.
        outer_radius: Outer ring radius (mm).
        thickness: Ring thickness along the local Z axis (mm).
        inner_radius: Inner radius (mm). 0 produces a solid disc.
        tilt_deg: Rotation about local X axis applied after construction.
        placement: Optional placement dict {"Base": {x,y,z}, "Rotation": {Axis: {x,y,z}, Angle: deg}}.
        recompute: Whether to recompute after creation. Default True.
    """
    params = {
        "outer_radius": outer_radius,
        "inner_radius": inner_radius,
        "thickness": thickness,
        "tilt_deg": tilt_deg,
    }
    if placement is not None:
        params["placement"] = placement
    try:
        parashell = get_parashell_connection()
        res = parashell.make_ring(doc_name, name, params, recompute)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(f"make_ring failed: {res.get('error')}")
        else:
            response = json_response({k: v for k, v in res.items() if k != "success"})
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"make_ring failed: {e}")
        return text_response(f"make_ring failed: {e}")


@mcp.tool()
def make_strut_between_points(
    ctx: Context,
    doc_name: str,
    name: str,
    p1: list[float],
    p2: list[float],
    radius: float,
    end_caps: Literal["flat", "round"] = "flat",
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """Create a cylindrical strut between two world-space points.

    Computes the direction vector and rotation automatically — replaces manual
    Vector / Rotation math for diagonal supports, frame elements, gantry struts.

    Args:
        doc_name: Document to add the strut to.
        name: Name for the new Part::Feature.
        p1: Start point [x, y, z] in mm.
        p2: End point [x, y, z] in mm.
        radius: Strut radius in mm.
        end_caps: "flat" (default) or "round" (hemispherical caps fused on each end).
        recompute: Whether to recompute after creation. Default True.
    """
    params = {"p1": p1, "p2": p2, "radius": radius, "end_caps": end_caps}
    try:
        parashell = get_parashell_connection()
        res = parashell.make_strut_between_points(doc_name, name, params, recompute)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(
                f"make_strut_between_points failed: {res.get('error')}"
            )
        else:
            response = json_response({k: v for k, v in res.items() if k != "success"})
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"make_strut_between_points failed: {e}")
        return text_response(f"make_strut_between_points failed: {e}")


@mcp.tool()
def make_gear(
    ctx: Context,
    doc_name: str,
    name: str,
    module: float,
    tooth_count: int,
    thickness: float,
    pressure_angle_deg: float = 20.0,
    hub_radius: float = 0.0,
    bore_radius: float = 0.0,
    helix_angle_deg: float = 0.0,
    placement: dict[str, Any] | None = None,
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """Create an involute spur (or helical) gear in one call.

    Generates a true involute tooth profile, extrudes it to the requested
    thickness, optionally fuses an axial hub, and optionally cuts a central bore.
    Replaces hand-built gears made from boxes-as-teeth fused to a disc.

    Geometry:
      pitch_radius = module * tooth_count / 2
      addendum     = module
      dedendum     = 1.25 * module
      base_radius  = pitch_radius * cos(pressure_angle)

    Helical gears (helix_angle_deg != 0) are produced by lofting twisted copies
    of the tooth profile.

    Args:
        doc_name: Document to add the gear to.
        name: Name for the new Part::Feature.
        module: Gear module in mm. Pitch diameter = module * tooth_count.
        tooth_count: Number of teeth (>= 4).
        thickness: Axial gear thickness in mm.
        pressure_angle_deg: Standard 20° unless you need a custom value.
        hub_radius: Optional cylindrical hub fused to the gear face. 0 = no hub.
        bore_radius: Optional cylindrical bore through the center. 0 = no bore.
        helix_angle_deg: Helical twist angle. 0 = spur gear.
        placement: Optional placement dict.
        recompute: Whether to recompute after creation. Default True.
    """
    params = {
        "module": module,
        "tooth_count": tooth_count,
        "thickness": thickness,
        "pressure_angle_deg": pressure_angle_deg,
        "hub_radius": hub_radius,
        "bore_radius": bore_radius,
        "helix_angle_deg": helix_angle_deg,
    }
    if placement is not None:
        params["placement"] = placement
    try:
        parashell = get_parashell_connection()
        res = parashell.make_gear(doc_name, name, params, recompute)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(f"make_gear failed: {res.get('error')}")
        else:
            response = json_response({k: v for k, v in res.items() if k != "success"})
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"make_gear failed: {e}")
        return text_response(f"make_gear failed: {e}")


@mcp.tool()
def make_segment_between_points(
    ctx: Context,
    doc_name: str,
    name: str,
    p1: list[float],
    p2: list[float],
    cross_section: Literal["circular", "box"] = "circular",
    radius: float | None = None,
    width: float | None = None,
    height: float | None = None,
    end_caps: Literal["flat", "round"] = "flat",
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """Create a segment (cylinder or box) between two world-space points.

    The required cross-section dimensions depend on 'cross_section':
      - "circular": pass 'radius'. Optional 'end_caps="round"' fuses
        hemispherical caps on each tip.
      - "box": pass 'width' (and optional 'height'; defaults to width for square cross-section).
        The box is centered on the segment axis.

    Direction vector and rotation are computed automatically — replaces manual
    Vector / Rotation cross-product math for diagonals like gatehouse chains,
    diagonal struts, frame elements, support cables, gantry rails.

    Args:
        doc_name: Document to add the segment to.
        name: Name for the new Part::Feature.
        p1: Start point [x, y, z] in mm.
        p2: End point [x, y, z] in mm.
        cross_section: "circular" or "box". Default circular.
        radius: Segment radius for circular cross-section.
        width: Box width for box cross-section.
        height: Box height for box cross-section. Defaults to width.
        end_caps: For circular cross-section only — "flat" or "round".
        recompute: Whether to recompute after creation. Default True.
    """
    params: dict[str, Any] = {
        "p1": p1,
        "p2": p2,
        "cross_section": cross_section,
        "end_caps": end_caps,
    }
    if radius is not None:
        params["radius"] = radius
    if width is not None:
        params["width"] = width
    if height is not None:
        params["height"] = height
    try:
        parashell = get_parashell_connection()
        res = parashell.make_segment_between_points(doc_name, name, params, recompute)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(
                f"make_segment_between_points failed: {res.get('error')}"
            )
        else:
            response = json_response({k: v for k, v in res.items() if k != "success"})
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"make_segment_between_points failed: {e}")
        return text_response(f"make_segment_between_points failed: {e}")


@mcp.tool()
def boolean_op(
    ctx: Context,
    doc_name: str,
    operation: Literal["union", "cut", "intersect"],
    operands: list[str],
    result_name: str | None = None,
    delete_operands: bool = False,
    recompute: bool = True,
    verify_growth: bool = True,
) -> list[TextContent | ImageContent]:
    """Run a single boolean operation on N operands in one call.

    Operations:
      - "union" / "fuse":  result = operand[0].fuse(operand[1..N-1])
      - "cut" / "difference":  result = operand[0] minus everything that follows
      - "intersect" / "common":  intersection of all operands

    Replaces the chain of intermediate Part::Fuse / Part::Cut feature objects
    when you only care about the final shape. With delete_operands=True the
    source objects are removed after the boolean, leaving a clean tree.

    Operands accept names or take_snapshot uids.

    Growth verification (verify_growth=True, default) measures the operand and
    result volumes itself instead of trusting the kernel's success flag. It
    rejects results that are physically impossible for the requested operation:
    a union whose volume is smaller than its largest operand (the classic
    silently-dropped-operand / hollow-result failure), a union larger than the
    sum of its operands, an intersection or cut larger than its inputs, or any
    result that collapses to zero volume. When a violation is detected the
    boolean is aborted, no result object is created, and the response reports
    the measured volumes so the failure is caught programmatically rather than
    only on a section cut. Set verify_growth=False to bypass the guard.

    Args:
        doc_name: Document containing the operands.
        operation: "union", "cut", or "intersect".
        operands: List of object names or uids (>= 2). Order matters for cuts.
        result_name: Optional name for the result Part::Feature. Auto-generated
                     when omitted.
        delete_operands: When True, remove the source operands after the boolean.
                         Default False.
        recompute: Whether to recompute after creation. Default True.
        verify_growth: When True (default), assert the result volume is
                       consistent with the operation and abort on violation.
    """
    try:
        parashell = get_parashell_connection()
        res = parashell.boolean_op(
            doc_name,
            operation,
            operands,
            result_name,
            delete_operands,
            recompute,
            verify_growth,
        )
        screenshot = parashell.get_active_screenshot()
        response = json_response({k: v for k, v in res.items() if k != "success"})
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"boolean_op failed: {e}")
        return text_response(f"boolean_op failed: {e}")


@mcp.tool()
def make_hollow_box(
    ctx: Context,
    doc_name: str,
    name: str,
    length: float,
    width: float,
    height: float,
    thickness: float,
    open_top: bool = False,
    open_bottom: bool = False,
    placement: dict[str, Any] | None = None,
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """Create a hollow box (outer minus inner) in one call.

    Replaces the manual outer-box-minus-inner-box pattern for curtain walls,
    moats, hollow plinths, container bodies. Outer dimensions are length × width
    × height; the cavity is shrunk by 'thickness' on each side.

    Args:
        doc_name: Document to add the hollow box to.
        name: Name for the new Part::Feature.
        length / width / height: Outer dimensions in mm.
        thickness: Wall thickness in mm. Must be < min(length, width)/2 and
                   (depending on open_top/bottom) < height/2.
        open_top: When True, the top face is removed (no ceiling).
        open_bottom: When True, the bottom face is removed (no floor).
        placement: Optional placement dict.
        recompute: Whether to recompute after creation. Default True.
    """
    params = {
        "length": length,
        "width": width,
        "height": height,
        "thickness": thickness,
        "open_top": open_top,
        "open_bottom": open_bottom,
    }
    if placement is not None:
        params["placement"] = placement
    try:
        parashell = get_parashell_connection()
        res = parashell.make_hollow_box(doc_name, name, params, recompute)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(f"make_hollow_box failed: {res.get('error')}")
        else:
            response = json_response({k: v for k, v in res.items() if k != "success"})
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"make_hollow_box failed: {e}")
        return text_response(f"make_hollow_box failed: {e}")


@mcp.tool()
def make_hollow_cylinder(
    ctx: Context,
    doc_name: str,
    name: str,
    outer_radius: float,
    height: float,
    thickness: float,
    open_top: bool = True,
    open_bottom: bool = False,
    placement: dict[str, Any] | None = None,
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """Create a hollow cylinder (outer cylinder minus inner cylinder) in one call.

    Replaces the manual outer-cylinder-minus-inner-cylinder pattern for wells,
    pipes, towers, silos. Inner radius = outer_radius - thickness.

    Args:
        doc_name: Document to add the cylinder to.
        name: Name for the new Part::Feature.
        outer_radius: Outer radius in mm.
        height: Height in mm.
        thickness: Wall thickness in mm. Must be < outer_radius.
        open_top: When True, the top is open. Default True (well-style).
        open_bottom: When True, the bottom is open.
        placement: Optional placement dict.
        recompute: Whether to recompute after creation. Default True.
    """
    params = {
        "outer_radius": outer_radius,
        "height": height,
        "thickness": thickness,
        "open_top": open_top,
        "open_bottom": open_bottom,
    }
    if placement is not None:
        params["placement"] = placement
    try:
        parashell = get_parashell_connection()
        res = parashell.make_hollow_cylinder(doc_name, name, params, recompute)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(f"make_hollow_cylinder failed: {res.get('error')}")
        else:
            response = json_response({k: v for k, v in res.items() if k != "success"})
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"make_hollow_cylinder failed: {e}")
        return text_response(f"make_hollow_cylinder failed: {e}")


@mcp.tool()
def make_arch_opening(
    ctx: Context,
    doc_name: str,
    name: str,
    width: float,
    height: float,
    depth: float,
    arch_kind: Literal["round", "pointed", "flat"] = "round",
    arch_height: float | None = None,
    placement: dict[str, Any] | None = None,
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """Create an arched opening solid (rectangular base + arched top) in one call.

    The shape is positioned with the bottom of the rectangular section at z=0,
    centered on x=0, and extending along Y by 'depth'. Subtract this from a
    wall (boolean_op operation="cut") to punch a doorway, gateway, or window.

    Arch kinds:
      - "round": semicircular arch — arch_height is fixed at width/2 and
        'arch_height' is ignored. Total opening height must exceed width/2.
      - "pointed": gothic-style isosceles triangle arch — arch_height defaults
        to width when omitted.
      - "flat": shallow segmental arch above a rectangle — arch_height defaults
        to width/4 when omitted.

    Args:
        doc_name: Document to add the opening solid to.
        name: Name for the new Part::Feature.
        width: Opening width in mm.
        height: Total opening height in mm (rectangle + arch combined).
        depth: Wall thickness the opening must pass through in mm.
        arch_kind: "round", "pointed", or "flat".
        arch_height: Override arch height. Ignored for round arches.
        placement: Optional placement dict.
        recompute: Whether to recompute after creation. Default True.
    """
    params: dict[str, Any] = {
        "width": width,
        "height": height,
        "depth": depth,
        "arch_kind": arch_kind,
    }
    if arch_height is not None:
        params["arch_height"] = arch_height
    if placement is not None:
        params["placement"] = placement
    try:
        parashell = get_parashell_connection()
        res = parashell.make_arch_opening(doc_name, name, params, recompute)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(f"make_arch_opening failed: {res.get('error')}")
        else:
            response = json_response({k: v for k, v in res.items() if k != "success"})
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"make_arch_opening failed: {e}")
        return text_response(f"make_arch_opening failed: {e}")


@mcp.tool()
def make_crenellated_wall(
    ctx: Context,
    doc_name: str,
    name: str,
    length: float,
    thickness: float,
    height: float,
    merlon_width: float,
    gap_width: float,
    merlon_height: float,
    start_with_merlon: bool = True,
    placement: dict[str, Any] | None = None,
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """Create a crenellated wall — base wall with merlons on top — in one call.

    Replaces hand-placed merlon loops for castle walls, fortifications, garden
    walls, parapets. The base wall has height (height - merlon_height); the
    merlons sit on top and step along the wall length with width 'merlon_width'
    separated by gaps of 'gap_width'.

    Args:
        doc_name: Document to add the wall to.
        name: Name for the new Part::Feature.
        length: Total wall length in mm.
        thickness: Wall thickness in mm.
        height: Total height including merlons in mm.
        merlon_width: Width of each merlon along the wall in mm.
        gap_width: Crenel (gap) width in mm.
        merlon_height: Height of merlons above the base wall in mm.
        start_with_merlon: When True, the wall begins with a merlon at x=0.
                           When False, it begins with a gap.
        placement: Optional placement dict.
        recompute: Whether to recompute after creation. Default True.
    """
    params = {
        "length": length,
        "thickness": thickness,
        "height": height,
        "merlon_width": merlon_width,
        "gap_width": gap_width,
        "merlon_height": merlon_height,
        "start_with_merlon": start_with_merlon,
    }
    if placement is not None:
        params["placement"] = placement
    try:
        parashell = get_parashell_connection()
        res = parashell.make_crenellated_wall(doc_name, name, params, recompute)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(
                f"make_crenellated_wall failed: {res.get('error')}"
            )
        else:
            response = json_response({k: v for k, v in res.items() if k != "success"})
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"make_crenellated_wall failed: {e}")
        return text_response(f"make_crenellated_wall failed: {e}")


@mcp.tool()
def make_pyramid(
    ctx: Context,
    doc_name: str,
    name: str,
    base_radius: float | None = None,
    base_sides: int = 4,
    height: float | None = None,
    base_rotation_deg: float = 0.0,
    base_points: list[list[float]] | None = None,
    apex: list[float] | None = None,
    placement: dict[str, Any] | None = None,
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """Create a pyramid solid in one call. Two modes:

    Regular polygon base (default):
        Pass base_radius (circumscribed-circle radius), base_sides (>=3),
        and height. The base sits on the XY plane centered at the origin,
        the apex is at (0, 0, height). 'base_rotation_deg' rotates the base
        polygon around its center for orientation tweaks. base_sides=4 gives
        a square pyramid (keep roof), base_sides=3 a tetrahedron-style spike,
        base_sides=8 an octagonal spire, and so on.

    Arbitrary polygon base:
        Pass base_points as a list of [x, y, z] points (any planar polygon)
        plus apex as a single [x, y, z] point. Useful for irregular roofs.

    Args:
        doc_name: Document to add the pyramid to.
        name: Name for the new Part::Feature.
        base_radius: Circumscribed-circle radius for the regular base.
        base_sides: Number of sides for the regular base (>=3). Default 4.
        height: Apex height above the regular base in mm.
        base_rotation_deg: Rotate the regular base around its center.
        base_points: Optional list of [x,y,z] points for an irregular base.
        apex: Apex point [x,y,z] when base_points is supplied.
        placement: Optional placement dict applied to the whole pyramid.
        recompute: Whether to recompute after creation. Default True.
    """
    params: dict[str, Any] = {
        "base_sides": base_sides,
        "base_rotation_deg": base_rotation_deg,
    }
    if base_radius is not None:
        params["base_radius"] = base_radius
    if height is not None:
        params["height"] = height
    if base_points:
        params["base_points"] = base_points
    if apex is not None:
        params["apex"] = apex
    if placement is not None:
        params["placement"] = placement
    try:
        parashell = get_parashell_connection()
        res = parashell.make_pyramid(doc_name, name, params, recompute)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(f"make_pyramid failed: {res.get('error')}")
        else:
            response = json_response({k: v for k, v in res.items() if k != "success"})
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"make_pyramid failed: {e}")
        return text_response(f"make_pyramid failed: {e}")


@mcp.tool()
def make_sketch_extrude(
    ctx: Context,
    doc_name: str,
    name: str,
    profile: list[dict[str, Any]],
    depth: float,
    direction: list[float] | None = None,
    placement: dict[str, Any] | None = None,
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """Build a 2D profile from line/arc segments and extrude it into a solid.

    The profile is a list of geometry dicts using the same schema as
    edit_sketch_geometry. Edges must form a closed loop. Common entries:

      LineSegment:
        {"type": "LineSegment", "start": [x, y], "end": [x, y]}

      ArcOfCircle:
        {"type": "ArcOfCircle", "center": [x, y], "radius": r,
         "start_angle": deg_or_rad, "end_angle": deg_or_rad,
         "angle_unit": "deg" | "rad"}

      Other supported types: Circle (closed-loop only), Point, Ellipse.

    Use this for arrow slits, pointed-arch windows, gothic shapes, custom
    door cutouts, irregular plate outlines — anything that's hard to express
    as a chain of boolean primitives.

    Args:
        doc_name: Document to add the extrusion to.
        name: Name for the new Part::Feature.
        profile: List of geometry dicts forming a closed wire on the XY plane.
        depth: Extrusion depth in mm. Positive = +Z when 'direction' is omitted.
        direction: Optional [dx, dy, dz] extrusion direction. Defaults to +Z.
        placement: Optional placement applied after extrusion (translate/rotate
                   the whole solid).
        recompute: Whether to recompute after creation. Default True.
    """
    params: dict[str, Any] = {
        "profile": profile,
        "depth": depth,
    }
    if direction is not None:
        params["direction"] = direction
    if placement is not None:
        params["placement"] = placement
    try:
        parashell = get_parashell_connection()
        res = parashell.make_sketch_extrude(doc_name, name, params, recompute)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(f"make_sketch_extrude failed: {res.get('error')}")
        else:
            response = json_response({k: v for k, v in res.items() if k != "success"})
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"make_sketch_extrude failed: {e}")
        return text_response(f"make_sketch_extrude failed: {e}")


@mcp.tool()
def set_appearance(
    ctx: Context,
    doc_name: str,
    targets: list[str],
    properties: dict[str, Any],
) -> list[TextContent]:
    """Apply a single set of ViewObject properties to many objects at once.

    Replaces the per-object setattr loop for ShapeColor / Transparency /
    Visibility / DisplayMode. Targets accept object names or take_snapshot uids.

    Recognised properties:
      - ShapeColor / LineColor / PointColor: [r, g, b] or [r, g, b, a] in [0, 1].
      - Transparency: int 0..100.
      - LineWidth: float.
      - PointSize: float.
      - Visibility: bool.
      - DisplayMode: "Shaded", "Wireframe", "Flat Lines", "Hidden line", "Points", "As is".
      - Any other ViewObject property exposed by the underlying object — set
        verbatim if it exists, otherwise reported in 'errors'.

    Args:
        doc_name: Document containing the targets.
        targets: List of object names or uids.
        properties: Dict of view properties to apply to every target.
    """
    try:
        res = get_parashell_connection().set_appearance(doc_name, targets, properties)
        if not res.get("success"):
            return text_response(f"set_appearance failed: {res.get('error')}")
        return json_response(
            {
                "applied": res.get("applied", []),
                "missing": res.get("missing", []),
                "errors": res.get("errors", []),
            }
        )
    except Exception as e:
        logger.error(f"set_appearance failed: {e}")
        return text_response(f"set_appearance failed: {e}")


@mcp.tool()
def get_bounding_box(
    ctx: Context,
    doc_name: str,
    target: str,
) -> list[TextContent]:
    """Return the bounding box of an object or subelement.

    Target accepts a plain object name, a take_snapshot uid (obj_/sub_), or a
    subelement reference like "Pad001#Face3". Reports min/max in each axis,
    side lengths (x_length / y_length / z_length), center, and 3D diagonal.

    Args:
        doc_name: Document containing the target.
        target: Object name, uid, or "Object#Face3"-style reference.
    """
    try:
        res = get_parashell_connection().get_bounding_box(doc_name, target)
        if not res.get("success"):
            return text_response(f"get_bounding_box failed: {res.get('error')}")
        return json_response(
            {
                "object": res.get("object"),
                "subelement": res.get("subelement", ""),
                "bbox": res.get("bbox"),
            }
        )
    except Exception as e:
        logger.error(f"get_bounding_box failed: {e}")
        return text_response(f"get_bounding_box failed: {e}")


@mcp.tool()
def measure_distance(
    ctx: Context,
    doc_name: str,
    a,
    b,
) -> list[TextContent]:
    """Measure the distance between two points, objects, or subelements.

    Each of 'a' and 'b' can be:
      - An object name or uid (uses the shape's center of mass / bbox center)
      - A subelement reference like "Pad001#Vertex2", "Pad001#Edge5", or
        "Pad001#Face3" (uses Vertex.Point, Edge midpoint via CenterOfMass,
        or face center)
      - A literal point: [x, y, z] or {"x": .., "y": .., "z": ..}

    Returns the absolute distance plus per-axis distances (distance_x/y/z) and
    the resolved point coordinates so the math can be verified.

    Args:
        doc_name: Document containing referenced objects.
        a: First endpoint identifier or literal point.
        b: Second endpoint identifier or literal point.
    """
    try:
        res = get_parashell_connection().measure_distance(doc_name, a, b)
        if not res.get("success"):
            return text_response(f"measure_distance failed: {res.get('error')}")
        return json_response({k: v for k, v in res.items() if k != "success"})
    except Exception as e:
        logger.error(f"measure_distance failed: {e}")
        return text_response(f"measure_distance failed: {e}")


@mcp.tool()
def get_view_with_overlays(
    ctx: Context,
    doc_name: str,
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
    ] = "Isometric",
    bbox_objects: list[str] | None = None,
    measurements: list[dict[str, Any]] | None = None,
    title: str | None = None,
    show_axis_legend: bool = True,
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
) -> list[ImageContent | TextContent]:
    """Get a viewport screenshot with axis legend, bounding-box dimensions, and distance overlays drawn on top.

    The base capture goes through the same pipeline as get_view (so display_mode,
    hide, show_only, highlight all work). Pillow then overlays:
      - An optional title bar at the top (handy for build-stage labels).
      - An XYZ axis legend in the corner (toggleable via show_axis_legend).
      - A bounding-box dimensions panel listing each requested object's
        x_length / y_length / z_length / center.
      - A measurements panel listing each requested distance with its label
        and per-axis components.

    measurements entries take the same form as measure_distance, plus an
    optional 'label':
      [
        {"a": "Tier1", "b": "Tier2", "label": "tier_gap"},
        {"a": [0, 0, 0], "b": "Sun#Vertex1", "label": "core_radius"}
      ]

    Args:
        doc_name: Document containing referenced objects.
        view_name: Standard view preset.
        bbox_objects: Object names / uids whose bbox dimensions should be drawn.
        measurements: List of distance entries (see above).
        title: Optional title shown across the top of the image.
        show_axis_legend: Whether to draw the XYZ axis legend. Default True.
        width / height: Screenshot pixel dimensions.
        focus_object: Object to focus on. Fits all if omitted.
        display_mode / hide / show_only / highlight: Same semantics as get_view.
    """
    try:
        parashell = get_parashell_connection()
        screenshot = parashell.get_active_screenshot(
            view_name,
            width,
            height,
            focus_object,
            display_mode,
            hide,
            show_only,
            highlight,
            None,
        )
        if screenshot is None:
            return text_response("Cannot get screenshot in the current view type")
        if not _is_valid_png_b64(screenshot):
            return text_response(
                f"Failed to capture {view_name} view with overlays: the renderer "
                "returned an empty image. Try a different view or verify the "
                "document has visible geometry."
            )

        bbox_lines: list[str] = []
        for ident in bbox_objects or []:
            r = parashell.get_bounding_box(doc_name, ident)
            if r.get("success"):
                bb = r.get("bbox") or {}
                bbox_lines.append(
                    f"{r.get('object')}: {bb.get('x_length', 0):.2f} x "
                    f"{bb.get('y_length', 0):.2f} x {bb.get('z_length', 0):.2f} mm"
                )
            else:
                bbox_lines.append(f"{ident}: <error: {r.get('error')}>")

        meas_results: list[dict[str, Any]] = []
        for entry in measurements or []:
            if not isinstance(entry, dict):
                continue
            a = entry.get("a")
            b = entry.get("b")
            if a is None or b is None:
                continue
            r = parashell.measure_distance(doc_name, a, b)
            if r.get("success"):
                m = {k: v for k, v in r.items() if k != "success"}
                if entry.get("label"):
                    m["label"] = entry["label"]
                meas_results.append(m)

        try:
            overlay_b64 = _draw_overlay_image(
                screenshot,
                title or "",
                bbox_lines,
                meas_results,
                bool(show_axis_legend),
            )
        except ImportError:
            return [
                TextContent(
                    type="text",
                    text="Pillow not available for overlay rendering — returning plain screenshot.",
                ),
                make_image_content(screenshot),
            ]

        size_kb = len(overlay_b64) * 3 / 4 / 1024
        header = (
            f"Captured {view_name} view with overlays "
            f"(bbox={len(bbox_lines)}, measurements={len(meas_results)}). "
            f"PNG ~{size_kb:.1f} KB."
        )
        if not _is_valid_png_b64(overlay_b64):
            return [
                TextContent(
                    type="text",
                    text=f"{header} (overlay rendering produced an empty image; returning plain screenshot.)",
                ),
                make_image_content(screenshot),
            ]
        return [
            TextContent(type="text", text=header),
            make_image_content(overlay_b64),
        ]
    except Exception as e:
        logger.error(f"get_view_with_overlays failed: {e}")
        return text_response(f"get_view_with_overlays failed: {e}")


@mcp.tool()
def capture_view_baseline(
    ctx: Context,
    label: str,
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
    ] = "Isometric",
    width: int | None = None,
    height: int | None = None,
    focus_object: str | None = None,
    display_mode: (
        Literal["Shaded", "Wireframe", "Flat Lines", "Hidden line", "Points", "As is"]
        | None
    ) = None,
    hide: list[str] | None = None,
    show_only: list[str] | None = None,
) -> list[TextContent | ImageContent]:
    """Capture a screenshot and store it under 'label' as a baseline for compare_views.

    Useful as the "before" snapshot before applying a change so a later
    compare_views(label, view_name=...) can show exactly what moved.

    Args:
        label: Identifier for the stored baseline (e.g. "before_chimney").
        view_name: Standard view preset.
        width / height: Screenshot pixel dimensions.
        focus_object: Object to focus on. Fits all if omitted.
        display_mode / hide / show_only: Same semantics as get_view.
    """
    try:
        parashell = get_parashell_connection()
        screenshot = parashell.get_active_screenshot(
            view_name,
            width,
            height,
            focus_object,
            display_mode,
            hide,
            show_only,
            None,
            None,
        )
        if screenshot is None:
            return text_response("Cannot get screenshot in the current view type")
        if not _is_valid_png_b64(screenshot):
            return text_response(
                "Failed to capture baseline: the renderer returned an empty image. "
                "The active view may not support offscreen rendering or the document "
                "may have no visible geometry."
            )
        state.view_baselines[label] = screenshot
        size_kb = len(screenshot) * 3 / 4 / 1024
        return [
            TextContent(
                type="text",
                text=f"Stored baseline '{label}' ({view_name}). PNG ~{size_kb:.1f} KB. Total baselines: {len(state.view_baselines)}.",
            ),
            make_image_content(screenshot),
        ]
    except Exception as e:
        logger.error(f"capture_view_baseline failed: {e}")
        return text_response(f"capture_view_baseline failed: {e}")


@mcp.tool()
def compare_views(
    ctx: Context,
    baseline_label: str,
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
    ] = "Isometric",
    width: int | None = None,
    height: int | None = None,
    focus_object: str | None = None,
    display_mode: (
        Literal["Shaded", "Wireframe", "Flat Lines", "Hidden line", "Points", "As is"]
        | None
    ) = None,
    hide: list[str] | None = None,
    show_only: list[str] | None = None,
    title: str | None = None,
) -> list[TextContent | ImageContent]:
    """Capture a current screenshot and diff it against a stored baseline.

    Returns a single composited image with three panels (baseline, current,
    pixel-level diff highlighted in red), plus a summary of how many pixels
    changed and the percentage of the frame that differs. Use this to
    programmatically confirm a stage moved exactly the geometry you expected
    instead of eyeballing two separate screenshots.

    Args:
        baseline_label: Label previously passed to capture_view_baseline.
        view_name: Standard view preset for the current capture.
        width / height: Screenshot pixel dimensions.
        focus_object: Object to focus on. Fits all if omitted.
        display_mode / hide / show_only: Same semantics as get_view.
        title: Optional title bar text drawn at the top of the diff image.
    """
    try:
        if baseline_label not in state.view_baselines:
            available = list(state.view_baselines.keys())
            return text_response(
                f"Baseline '{baseline_label}' not found. Available baselines: {available}"
            )
        before_b64 = state.view_baselines[baseline_label]

        parashell = get_parashell_connection()
        after_b64 = parashell.get_active_screenshot(
            view_name,
            width,
            height,
            focus_object,
            display_mode,
            hide,
            show_only,
            None,
            None,
        )
        if after_b64 is None:
            return text_response("Cannot get screenshot in the current view type")
        if not _is_valid_png_b64(after_b64):
            return text_response(
                "Failed to capture current view for diff: the renderer returned an "
                "empty image. Try a different view or verify the document has visible "
                "geometry."
            )
        if not _is_valid_png_b64(before_b64):
            return text_response(
                f"Stored baseline '{baseline_label}' is invalid (empty image). "
                "Recapture the baseline with capture_view_baseline and try again."
            )

        try:
            diff_b64, stats = _compose_diff_image(
                before_b64,
                after_b64,
                title or f"Diff: {baseline_label} \u2192 current",
                f"baseline:{baseline_label}",
                "current",
            )
        except ImportError:
            return [
                TextContent(
                    type="text",
                    text="Pillow not available for diff rendering — returning baseline and current side by side.",
                ),
                make_image_content(before_b64),
                make_image_content(after_b64),
            ]

        header = (
            f"Diff '{baseline_label}' vs current ({view_name}): "
            f"{stats['changed_pixels']} / {stats['total_pixels']} pixels changed "
            f"({stats['percent_changed']:.2f}%)."
        )
        if not _is_valid_png_b64(diff_b64):
            return text_response(f"{header} (diff rendering produced an empty image.)")
        return [
            TextContent(type="text", text=header),
            make_image_content(diff_b64),
        ]
    except Exception as e:
        logger.error(f"compare_views failed: {e}")
        return text_response(f"compare_views failed: {e}")


@mcp.tool()
def list_view_baselines(ctx: Context) -> list[TextContent]:
    """List the labels currently stored by capture_view_baseline.

    Returns the set of identifiers that compare_views can reference.
    """
    return json_response(
        {
            "count": len(state.view_baselines),
            "labels": sorted(state.view_baselines.keys()),
        }
    )


@mcp.tool()
def clear_view_baselines(
    ctx: Context,
    label: str | None = None,
) -> list[TextContent]:
    """Remove stored baselines.

    Pass a 'label' to remove a single baseline, or omit to clear all of them.

    Args:
        label: Specific baseline label to remove. None / omitted clears all.
    """
    if label is None:
        n = len(state.view_baselines)
        state.view_baselines.clear()
        return text_response(f"Cleared {n} baseline(s).")
    if label not in state.view_baselines:
        return text_response(f"Baseline '{label}' not found.")
    del state.view_baselines[label]
    return text_response(
        f"Removed baseline '{label}'. Remaining: {len(state.view_baselines)}."
    )


@mcp.tool()
def create_group(
    ctx: Context,
    doc_name: str,
    name: str,
    members: list[str] | None = None,
    parent: str | None = None,
) -> list[TextContent | ImageContent]:
    """Create an App::DocumentObjectGroup and optionally populate it.

    Groups are a lightweight container — useful for organizing a flat object
    list into Base / Column / PlanetSystem.Earth / etc. and for applying a
    single placement to a whole sub-assembly.

    Members and parent accept either object names or take_snapshot uids.

    Args:
        doc_name: Document to create the group in.
        name: Name for the new group.
        members: Optional list of objects to move into the group at creation.
        parent: Optional parent group/container the new group should live inside.
    """
    try:
        parashell = get_parashell_connection()
        res = parashell.create_group(doc_name, name, members or [], parent)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(f"create_group failed: {res.get('error')}")
        else:
            response = json_response({k: v for k, v in res.items() if k != "success"})
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"create_group failed: {e}")
        return text_response(f"create_group failed: {e}")


@mcp.tool()
def add_to_group(
    ctx: Context,
    doc_name: str,
    group: str,
    members: list[str],
) -> list[TextContent | ImageContent]:
    """Move existing objects into a group.

    Group and members accept either object names or take_snapshot uids.

    Args:
        doc_name: Document containing the objects.
        group: Group name or uid.
        members: List of object names / uids to move into the group.
    """
    try:
        parashell = get_parashell_connection()
        res = parashell.add_to_group(doc_name, group, members)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(f"add_to_group failed: {res.get('error')}")
        else:
            response = json_response({k: v for k, v in res.items() if k != "success"})
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"add_to_group failed: {e}")
        return text_response(f"add_to_group failed: {e}")


@mcp.tool()
def remove_from_group(
    ctx: Context,
    doc_name: str,
    group: str,
    members: list[str],
) -> list[TextContent | ImageContent]:
    """Remove objects from a group without deleting them.

    Args:
        doc_name: Document containing the objects.
        group: Group name or uid.
        members: List of object names / uids to remove from the group.
    """
    try:
        parashell = get_parashell_connection()
        res = parashell.remove_from_group(doc_name, group, members)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(f"remove_from_group failed: {res.get('error')}")
        else:
            response = json_response({k: v for k, v in res.items() if k != "success"})
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"remove_from_group failed: {e}")
        return text_response(f"remove_from_group failed: {e}")


@mcp.tool()
def transaction_create(
    ctx: Context,
    doc_name: str,
    label: str | None = None,
    reason: str | None = None,
) -> list[TextContent]:
    """Open a new transaction against a document and get its id.

    Transactions work like Terraform: open one here, route every edit
    (create_object, edit_object, delete_object, insert_part_from_library,
    execute_code, and any other model change) through its id while it is open,
    review the pending changes with transaction_plan, then transaction_apply to
    persist and save them or transaction_cancel to roll everything back. Only one
    transaction can be open per document at a time.

    Args:
        doc_name: Document to open the transaction on.
        label: Optional human label for the transaction.
        reason: Optional explanation of what this transaction is for.
    """
    try:
        res = get_parashell_connection().transaction_create(doc_name, label, reason)
        if not res.get("success"):
            return text_response(f"transaction_create failed: {res.get('error')}")
        return json_response(res["transaction"])
    except Exception as e:
        logger.error(f"transaction_create failed: {e}")
        return text_response(f"transaction_create failed: {e}")


@mcp.tool()
def transaction_plan(
    ctx: Context,
    transaction_id: str,
) -> list[TextContent]:
    """Preview the pending changes of a transaction without persisting them.

    Returns a Terraform-style plan of what would change on apply: objects to add,
    change, and destroy, plus the recorded operation log. Safe to call repeatedly.

    Args:
        transaction_id: Id of the transaction returned by transaction_create.
    """
    try:
        res = get_parashell_connection().transaction_plan(transaction_id)
        if not res.get("success"):
            return text_response(f"transaction_plan failed: {res.get('error')}")
        return json_response(
            {
                "transaction": res["transaction"],
                "plan": res["plan"],
                "summary": res["summary"],
            }
        )
    except Exception as e:
        logger.error(f"transaction_plan failed: {e}")
        return text_response(f"transaction_plan failed: {e}")


@mcp.tool()
def transaction_apply(
    ctx: Context,
    transaction_id: str,
) -> list[TextContent | ImageContent]:
    """Apply an open transaction: commit its changes, recompute, and save.

    Finalizes every edit made under the transaction as a single atomic change,
    recomputes the document, and autosaves it (to its existing path, or to your
    home directory as <Name>.FCStd if it has none). The transaction becomes
    'applied'.

    Args:
        transaction_id: Id of the open transaction to apply.
    """
    try:
        parashell = get_parashell_connection()
        res = parashell.transaction_apply(transaction_id)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(f"transaction_apply failed: {res.get('error')}")
        else:
            response = json_response(
                {
                    "transaction": res["transaction"],
                    "applied": res["applied"],
                    "summary": res["summary"],
                    "autosave": res["autosave"],
                }
            )
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"transaction_apply failed: {e}")
        return text_response(f"transaction_apply failed: {e}")


@mcp.tool()
def transaction_cancel(
    ctx: Context,
    transaction_id: str,
) -> list[TextContent | ImageContent]:
    """Cancel a transaction and roll back its changes.

    For an open transaction this aborts and undoes every change made under it.
    For an already-applied transaction it undoes the committed change (only
    possible if no newer transaction sits on top of it). The transaction becomes
    'cancelled' and can then be removed with transaction_delete.

    Args:
        transaction_id: Id of the transaction to cancel.
    """
    try:
        parashell = get_parashell_connection()
        res = parashell.transaction_cancel(transaction_id)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(f"transaction_cancel failed: {res.get('error')}")
        else:
            response = json_response(res["transaction"])
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"transaction_cancel failed: {e}")
        return text_response(f"transaction_cancel failed: {e}")


@mcp.tool()
def transaction_delete(
    ctx: Context,
    transaction_id: str,
) -> list[TextContent]:
    """Permanently remove a transaction record.

    Only cancelled transactions can be deleted; cancel an open or applied
    transaction first. This purges the bookkeeping record only — the document is
    not modified.

    Args:
        transaction_id: Id of the cancelled transaction to delete.
    """
    try:
        res = get_parashell_connection().transaction_delete(transaction_id)
        if not res.get("success"):
            return text_response(f"transaction_delete failed: {res.get('error')}")
        return text_response(
            f"Transaction '{res['deleted']}' deleted from '{res['document']}'."
        )
    except Exception as e:
        logger.error(f"transaction_delete failed: {e}")
        return text_response(f"transaction_delete failed: {e}")


@mcp.tool()
def transaction_list(
    ctx: Context,
    doc_name: str | None = None,
) -> list[TextContent]:
    """List tracked transactions and their status.

    Args:
        doc_name: Optional document to filter by. If omitted, lists all
            transactions across every document.
    """
    try:
        res = get_parashell_connection().transaction_list(doc_name)
        if not res.get("success"):
            return text_response(f"transaction_list failed: {res.get('error')}")
        return json_response(res["transactions"])
    except Exception as e:
        logger.error(f"transaction_list failed: {e}")
        return text_response(f"transaction_list failed: {e}")


@mcp.tool()
def transaction_get(
    ctx: Context,
    transaction_id: str,
) -> list[TextContent]:
    """Get the full record of a single transaction, including its operation log.

    Args:
        transaction_id: Id of the transaction to inspect.
    """
    try:
        res = get_parashell_connection().transaction_get(transaction_id)
        if not res.get("success"):
            return text_response(f"transaction_get failed: {res.get('error')}")
        return json_response(res["transaction"])
    except Exception as e:
        logger.error(f"transaction_get failed: {e}")
        return text_response(f"transaction_get failed: {e}")


@mcp.tool()
def rollback_to_transaction(
    ctx: Context,
    transaction_id: str,
) -> list[TextContent | ImageContent]:
    """Hard-reset a document to the exact state of an applied transaction.

    Like 'git reset --hard <commit>': restores the document to the checkpoint
    captured when the given transaction was applied and discards every change
    made after it, no matter how many transactions sit on top. Transactions
    newer than the target are marked cancelled. Only applied transactions have a
    checkpoint to roll back to. This destroys later work — confirm with the user
    before using it when applied changes would be lost.

    Args:
        transaction_id: Id of the applied transaction to roll back to.
    """
    try:
        parashell = get_parashell_connection()
        res = parashell.rollback_to_transaction(transaction_id)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(
                f"rollback_to_transaction failed: {res.get('error')}"
            )
        else:
            response = json_response(
                {
                    "restored_to": res["restored_to"],
                    "document": res["document"],
                    "superseded": res["superseded"],
                    "autosave": res["autosave"],
                }
            )
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"rollback_to_transaction failed: {e}")
        return text_response(f"rollback_to_transaction failed: {e}")


@mcp.tool()
def is_file_saved(
    ctx: Context,
    doc_name: str | None = None,
) -> list[TextContent]:
    """Report whether a document is saved to a file on disk.

    Args:
        doc_name: Document to check. If omitted, the active document is used.
    """
    try:
        res = get_parashell_connection().is_file_saved(doc_name)
        if not res.get("success"):
            return text_response(f"is_file_saved failed: {res.get('error')}")
        return json_response(
            {
                "document": res["document"],
                "saved": res["saved"],
                "path": res["path"],
            }
        )
    except Exception as e:
        logger.error(f"is_file_saved failed: {e}")
        return text_response(f"is_file_saved failed: {e}")


@mcp.tool()
def request_file_save(
    ctx: Context,
    doc_name: str | None = None,
    suggested_name: str | None = None,
) -> list[TextContent]:
    """Ask the user where to save a model via a save-location prompt.

    Opens a dialog letting the user pick a folder and a file name (the .FCStd
    extension is fixed), then saves the document there. Use this when a model has
    no save location yet so applied changes persist where the user wants. Returns
    where the model was saved, or that the user cancelled.

    Args:
        doc_name: Document to save. If omitted, the active document is used.
        suggested_name: Optional default file name to pre-fill (without extension).
    """
    try:
        res = get_parashell_connection().request_file_save(doc_name, suggested_name)
        if not res.get("success"):
            return text_response(f"request_file_save failed: {res.get('error')}")
        if res.get("cancelled"):
            return text_response(
                f"Save cancelled by user; '{res['document']}' is not yet saved to a "
                "chosen location."
            )
        return json_response(
            {
                "document": res["document"],
                "saved": res["saved"],
                "path": res["path"],
                "directory": res["directory"],
                "filename": res["filename"],
            }
        )
    except Exception as e:
        logger.error(f"request_file_save failed: {e}")
        return text_response(f"request_file_save failed: {e}")


@mcp.tool()
def list_documents(ctx: Context) -> list[TextContent]:
    """Get the list of currently open documents in Parashell."""
    return json_response(get_parashell_connection().list_documents())


@mcp.tool()
def get_selection(ctx: Context) -> list[TextContent]:
    """Get the objects the user currently has selected in the Parashell viewport.

    Returns each selected object with its document, internal name, label, TypeId,
    and any selected sub-elements (such as Face1, Edge3, Vertex2). Use this to
    resolve what the user means by "this", "that", or "the selected" object.
    """
    return json_response(get_parashell_connection().get_selection())


@mcp.tool()
def list_techdraw_pages(ctx: Context, doc_name: str | None = None) -> list[TextContent]:
    """List the TechDraw drawing pages in a Parashell document.

    Returns each TechDraw::DrawPage with its label, template size (Width/Height in
    mm and orientation), page scale, and the child views placed on it (name, type,
    scale, projection direction, and source object). Use this to discover which
    page or view to render with get_techdraw_page.

    Args:
        doc_name: Name of the document to inspect. Defaults to the active document.
    """
    result = get_parashell_connection().list_techdraw_pages(doc_name)
    if not result.get("success"):
        return text_response(result.get("error", "Could not list TechDraw pages."))
    pages = result.get("pages") or []
    if not pages:
        return text_response(
            f"Document '{result.get('document')}' has no TechDraw pages. "
            "Create one with execute_code (App.activeDocument().addObject"
            "('TechDraw::DrawPage', 'Page') plus a template and views)."
        )
    return json_response(result)


@mcp.tool()
def get_techdraw_page(
    ctx: Context,
    page_name: str | None = None,
    doc_name: str | None = None,
    width: int | None = None,
    height: int | None = None,
) -> list[ImageContent | TextContent]:
    """Render a TechDraw drawing page to a PNG image.

    TechDraw pages cannot be captured with the 3D viewport screenshot tools
    (get_view / get_ortho) because the drawing view has no offscreen 3D renderer.
    This tool exports the page to SVG via TechDraw and rasterizes it to a PNG so
    the drawing — its projected views, dimensions, annotations, and title block —
    can be seen directly. The page does not need to be the foreground tab.

    Args:
        page_name: Name or label of the TechDraw page to render. Defaults to the
                   first page in the document. Use list_techdraw_pages to discover names.
        doc_name: Name of the document. Defaults to the active document.
        width: Output width in pixels. If only one of width/height is given, the
               other is derived from the page aspect ratio. If both are omitted,
               the page is rendered at a legible resolution preserving its aspect ratio.
        height: Output height in pixels. See width.
    """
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
    return text_response(result.get("error", "Failed to render the TechDraw page."))


@mcp.tool()
def calc_capabilities(ctx: Context) -> list[TextContent]:
    """Introspect the Calcinator scientific engine.

    Returns every available tool with its supported operations, the callable
    functions and constants reachable from calc_evaluate, and the installed
    numpy/scipy/sympy versions. Call this first to discover what is possible
    before invoking the other calc_* tools.
    """
    return json_response(calcinator.capabilities())


@mcp.tool()
def calc_describe(ctx: Context, name: str) -> list[TextContent]:
    """Describe a single function or constant in the calc_evaluate namespace.

    Args:
        name: Symbol to inspect (e.g. 'erf', 'np_linspace', 'pi'). Partial
            names return close matches so you can discover the exact spelling.
    """
    return json_response(calcinator.describe(name))


@mcp.tool()
def calc_evaluate(
    ctx: Context, expression: str, variables: dict[str, Any] | None = None
) -> list[TextContent]:
    """Numerically evaluate a scientific expression.

    Runs against a rich namespace: Python math/cmath, numpy (prefixed np_, e.g.
    np_linspace, np_mean), and the modules math, np, stats, optimize, linalg,
    special, constants, and sp. Use ** for powers and * for multiplication.

    Args:
        expression: The expression to evaluate, e.g. 'sin(pi/4)**2 + cos(pi/4)**2'
            or 'np_mean(np_array([1, 2, 3, 4]))'.
        variables: Optional mapping of names to numbers or lists bound before
            evaluation; lists become numpy arrays.
    """
    return json_response(calcinator.evaluate(expression, variables))


@mcp.tool()
def calc_solve(ctx: Context, equations: Any, unknowns: Any = None) -> list[TextContent]:
    """Solve an equation or a system of equations symbolically.

    Args:
        equations: A single equation string or a list of them. Each may use '='
            (e.g. 'x**2 - 5*x + 6 = 0') or be an expression assumed equal to zero.
        unknowns: Optional symbol name or list of names to solve for. When omitted,
            every free symbol is solved for.
    """
    return json_response(calcinator.solve_equation(equations, unknowns))


@mcp.tool()
def calc_differentiate(
    ctx: Context, expression: str, variable: str = "x", order: int = 1
) -> list[TextContent]:
    """Compute the symbolic derivative of an expression.

    Args:
        expression: The expression to differentiate, e.g. 'sin(x)*exp(x)'.
        variable: The differentiation variable. Default 'x'.
        order: The derivative order as a positive integer. Default 1.
    """
    return json_response(calcinator.differentiate(expression, variable, order))


@mcp.tool()
def calc_integrate(
    ctx: Context,
    expression: str,
    variable: str = "x",
    lower: Any = None,
    upper: Any = None,
) -> list[TextContent]:
    """Compute a definite or indefinite integral symbolically.

    Args:
        expression: The integrand, e.g. 'x**2' or '1/x'.
        variable: The integration variable. Default 'x'.
        lower: Lower bound for a definite integral. Omit for an indefinite one.
        upper: Upper bound for a definite integral. Omit for an indefinite one.
    """
    return json_response(
        calcinator.integrate_expression(expression, variable, lower, upper)
    )


@mcp.tool()
def calc_limit(
    ctx: Context,
    expression: str,
    variable: str = "x",
    point: Any = "0",
    direction: str = "+",
) -> list[TextContent]:
    """Compute the limit of an expression as a variable approaches a point.

    Args:
        expression: The expression, e.g. 'sin(x)/x'.
        variable: The variable that approaches the point. Default 'x'.
        point: Target value; accepts numbers or 'oo'/'-oo' for infinity. Default '0'.
        direction: Approach side, one of '+', '-', or '+-'. Default '+'.
    """
    return json_response(
        calcinator.limit_expression(expression, variable, point, direction)
    )


@mcp.tool()
def calc_series(
    ctx: Context,
    expression: str,
    variable: str = "x",
    point: Any = 0,
    order: int = 6,
) -> list[TextContent]:
    """Compute the Taylor or Laurent series of an expression.

    Args:
        expression: The expression to expand, e.g. 'exp(x)'.
        variable: The expansion variable. Default 'x'.
        point: The point to expand about. Default 0.
        order: The truncation order as a positive integer. Default 6.
    """
    return json_response(
        calcinator.series_expansion(expression, variable, point, order)
    )


@mcp.tool()
def calc_transform(
    ctx: Context, expression: str, operation: str = "simplify"
) -> list[TextContent]:
    """Rewrite an expression with a symbolic transformation.

    Args:
        expression: The expression to transform, e.g. '(x + 1)**2'.
        operation: One of simplify, expand, factor, cancel, apart, together,
            trigsimp, expand_trig, radsimp, ratsimp, powsimp, logcombine,
            expand_log, nsimplify. Default 'simplify'.
    """
    return json_response(calcinator.transform_expression(expression, operation))


@mcp.tool()
def calc_summation(
    ctx: Context,
    expression: str,
    variable: str = "x",
    lower: Any = 0,
    upper: Any = 10,
) -> list[TextContent]:
    """Evaluate the summation of an expression over an index range.

    Args:
        expression: The summand, e.g. 'x**2'.
        variable: The index variable. Default 'x'.
        lower: Lower index bound. Default 0.
        upper: Upper index bound; accepts 'oo' for infinite series. Default 10.
    """
    return json_response(calcinator.summation(expression, variable, lower, upper))


@mcp.tool()
def calc_product(
    ctx: Context,
    expression: str,
    variable: str = "x",
    lower: Any = 1,
    upper: Any = 10,
) -> list[TextContent]:
    """Evaluate the product of an expression over an index range.

    Args:
        expression: The factor, e.g. 'x'.
        variable: The index variable. Default 'x'.
        lower: Lower index bound. Default 1.
        upper: Upper index bound. Default 10.
    """
    return json_response(
        calcinator.product_sequence(expression, variable, lower, upper)
    )


@mcp.tool()
def calc_matrix(
    ctx: Context,
    operation: str,
    matrix: list[list[Any]],
    matrix_b: list[list[Any]] | None = None,
    vector: list[Any] | None = None,
) -> list[TextContent]:
    """Perform linear algebra on matrices.

    Unary operations: determinant, inverse, transpose, rank, trace,
    eigenvalues, eigenvectors, nullspace, rref, norm. Binary operations:
    add, subtract, multiply (need matrix_b) and solve (needs vector as the
    right-hand side). Numeric matrices use numpy; symbolic entries use sympy.

    Args:
        operation: The operation name from the lists above.
        matrix: The primary matrix as a list of equal-length rows.
        matrix_b: The second matrix for add, subtract, or multiply.
        vector: The right-hand side for solve.
    """
    return json_response(
        calcinator.matrix_operation(operation, matrix, matrix_b, vector)
    )


@mcp.tool()
def calc_vector(
    ctx: Context,
    operation: str,
    vector_a: list[Any],
    vector_b: Any = None,
) -> list[TextContent]:
    """Perform vector algebra.

    Operations: dot, cross, add, subtract, scale, norm, normalize, angle,
    projection. cross requires two 3-D vectors; scale expects vector_b to be a
    numeric scalar; norm and normalize ignore vector_b.

    Args:
        operation: The operation name from the list above.
        vector_a: The first vector as a 1-D list.
        vector_b: The second vector, or a scalar for scale.
    """
    return json_response(calcinator.vector_operation(operation, vector_a, vector_b))


@mcp.tool()
def calc_statistics(
    ctx: Context,
    operation: str,
    data: list[float],
    data_y: list[float] | None = None,
    confidence: float = 0.95,
    popmean: float = 0.0,
) -> list[TextContent]:
    """Compute statistics, correlation, regression, and hypothesis tests.

    Operations: describe, mean, median, std, variance, sum, min, max,
    correlation, linear_regression, confidence_interval, t_test_1samp,
    t_test_ind. The paired operations (correlation, linear_regression,
    t_test_ind) require data_y.

    Args:
        operation: The operation name from the list above.
        data: The primary numeric sample.
        data_y: The second sample for paired operations.
        confidence: Confidence level in (0, 1) for confidence_interval. Default 0.95.
        popmean: Population mean tested by t_test_1samp. Default 0.0.
    """
    return json_response(
        calcinator.statistics(operation, data, data_y, confidence, popmean)
    )


@mcp.tool()
def calc_distribution(
    ctx: Context,
    name: str,
    operation: str,
    x: Any = None,
    params: list[float] | None = None,
    q: float | None = None,
) -> list[TextContent]:
    """Evaluate a SciPy probability distribution.

    Args:
        name: The scipy.stats distribution name, e.g. 'norm', 'binom', 't'.
        operation: One of pdf, cdf, ppf, stats. pdf/cdf need x, ppf needs q.
        x: The value at which to evaluate pdf or cdf.
        params: Distribution shape, location, and scale parameters in order.
        q: A probability in (0, 1) for ppf (the inverse cdf).
    """
    return json_response(calcinator.distribution(name, operation, x, params, q))


@mcp.tool()
def calc_constant(ctx: Context, name: str) -> list[TextContent]:
    """Look up a physical or mathematical constant.

    Args:
        name: The constant name, e.g. 'pi', 'golden', 'speed of light in vacuum',
            or any key from scipy.constants.physical_constants. Partial names
            return suggestions.
    """
    return json_response(calcinator.constant(name))


@mcp.tool()
def create_spreadsheet(
    ctx: Context,
    doc_name: str,
    name: str = "Spreadsheet",
    label: str | None = None,
) -> list[TextContent]:
    """Create a new Spreadsheet::Sheet object in a Parashell document.

    Spreadsheets hold tabular data and parametric values. Cells can carry
    literal text, numbers, or formulas (prefix with '='), and any cell can be
    given an alias so model expressions reference it by a readable name.

    Args:
        doc_name: Document to create the spreadsheet in.
        name: Internal object name. Parashell may adjust it to keep it unique.
        label: Optional human-readable label shown in the tree.
    """
    try:
        res = get_parashell_connection().create_spreadsheet(doc_name, name, label)
        if res.get("success"):
            return text_response(
                f"Spreadsheet '{res['sheet_name']}' (label '{res['label']}') "
                f"created in '{doc_name}'."
            )
        return text_response(f"Failed to create spreadsheet: {res.get('error')}")
    except Exception as e:
        logger.error(f"create_spreadsheet failed: {e}")
        return text_response(f"create_spreadsheet failed: {e}")


@mcp.tool()
def list_spreadsheets(ctx: Context, doc_name: str) -> list[TextContent]:
    """List every Spreadsheet::Sheet in a document with its used-cell count.

    Args:
        doc_name: Document to inspect.
    """
    try:
        res = get_parashell_connection().list_spreadsheets(doc_name)
        if not res.get("success"):
            return text_response(f"list_spreadsheets failed: {res.get('error')}")
        return json_response(res.get("spreadsheets", []))
    except Exception as e:
        logger.error(f"list_spreadsheets failed: {e}")
        return text_response(f"list_spreadsheets failed: {e}")


@mcp.tool()
def read_spreadsheet(
    ctx: Context,
    doc_name: str,
    sheet_name: str,
    cell_range: list[str] | str | None = None,
) -> list[TextContent]:
    """Read cells from a spreadsheet, returning content, computed value, alias, and styling.

    For each cell this returns the stored content (the literal or formula text),
    the evaluated value, and any alias, display unit, style, alignment, and
    foreground/background colors that are set.

    Args:
        doc_name: Document containing the spreadsheet.
        sheet_name: Spreadsheet object name.
        cell_range: A single cell ("B3"), a range ("A1:C10"), or a list of cells
            and ranges. If omitted, every used cell in the sheet is returned.
    """
    try:
        res = get_parashell_connection().get_spreadsheet(
            doc_name, sheet_name, cell_range
        )
        if not res.get("success"):
            return text_response(f"read_spreadsheet failed: {res.get('error')}")
        return json_response(
            {
                "sheet_name": res.get("sheet_name"),
                "label": res.get("label"),
                "cell_count": res.get("cell_count"),
                "cells": res.get("cells", []),
            }
        )
    except Exception as e:
        logger.error(f"read_spreadsheet failed: {e}")
        return text_response(f"read_spreadsheet failed: {e}")


@mcp.tool()
def set_spreadsheet_cells(
    ctx: Context,
    doc_name: str,
    sheet_name: str,
    cells: dict[str, Any],
    recompute: bool = True,
) -> list[TextContent]:
    """Write content to one or more spreadsheet cells (create or update).

    Each value is stored as cell content: plain text stays text, a numeric
    string becomes a number, and a string starting with '=' becomes a formula
    (e.g. "=A1*B1" or "=Box.Length"). Setting a value to an empty string clears
    that cell's content.

    Args:
        doc_name: Document containing the spreadsheet.
        sheet_name: Spreadsheet object name.
        cells: Mapping of cell address to content, e.g.
            {"A1": "Width", "B1": "100", "B2": "=B1*2"}.
        recompute: Recompute the document after writing. Default True.
    """
    try:
        res = get_parashell_connection().set_spreadsheet_cells(
            doc_name, sheet_name, cells, recompute
        )
        if not res.get("success"):
            return text_response(f"set_spreadsheet_cells failed: {res.get('error')}")
        updated = res.get("updated", [])
        return text_response(
            f"Updated {len(updated)} cell(s) in '{sheet_name}': {', '.join(updated)}"
        )
    except Exception as e:
        logger.error(f"set_spreadsheet_cells failed: {e}")
        return text_response(f"set_spreadsheet_cells failed: {e}")


@mcp.tool()
def clear_spreadsheet_cells(
    ctx: Context,
    doc_name: str,
    sheet_name: str,
    ranges: list[str] | str,
    recompute: bool = True,
) -> list[TextContent]:
    """Clear the content and style of cells (delete).

    Args:
        doc_name: Document containing the spreadsheet.
        sheet_name: Spreadsheet object name.
        ranges: A single cell ("B3"), a range ("A1:C10"), or a list of cells and
            ranges to clear.
        recompute: Recompute the document after clearing. Default True.
    """
    try:
        res = get_parashell_connection().clear_spreadsheet_cells(
            doc_name, sheet_name, ranges, recompute
        )
        if not res.get("success"):
            return text_response(f"clear_spreadsheet_cells failed: {res.get('error')}")
        cleared = res.get("cleared", [])
        return text_response(f"Cleared {len(cleared)} cell(s) in '{sheet_name}'.")
    except Exception as e:
        logger.error(f"clear_spreadsheet_cells failed: {e}")
        return text_response(f"clear_spreadsheet_cells failed: {e}")


@mcp.tool()
def set_spreadsheet_aliases(
    ctx: Context,
    doc_name: str,
    sheet_name: str,
    aliases: dict[str, str],
    recompute: bool = True,
) -> list[TextContent]:
    """Assign or remove cell aliases so model expressions can reference them by name.

    Once cell B1 has the alias "width", expressions elsewhere can use
    "Spreadsheet.width" and object properties can bind to it. Pass an empty
    string as the alias to remove an existing alias from a cell.

    Args:
        doc_name: Document containing the spreadsheet.
        sheet_name: Spreadsheet object name.
        aliases: Mapping of cell address to alias, e.g. {"B1": "width", "B2": "height"}.
        recompute: Recompute the document afterward. Default True.
    """
    try:
        res = get_parashell_connection().set_spreadsheet_aliases(
            doc_name, sheet_name, aliases, recompute
        )
        if not res.get("success"):
            return text_response(f"set_spreadsheet_aliases failed: {res.get('error')}")
        return json_response({"aliases": res.get("aliases", {})})
    except Exception as e:
        logger.error(f"set_spreadsheet_aliases failed: {e}")
        return text_response(f"set_spreadsheet_aliases failed: {e}")


@mcp.tool()
def style_spreadsheet_cells(
    ctx: Context,
    doc_name: str,
    sheet_name: str,
    targets: list[str] | str,
    style: list[str] | None = None,
    foreground: list[float] | None = None,
    background: list[float] | None = None,
    alignment: list[str] | None = None,
    display_unit: str | None = None,
    style_options: Literal["replace", "add", "remove"] = "replace",
    recompute: bool = True,
) -> list[TextContent]:
    """Apply text styling, colors, alignment, and display units to cells.

    Args:
        doc_name: Document containing the spreadsheet.
        sheet_name: Spreadsheet object name.
        targets: A cell, a range ("A1:C1"), or a list of cells/ranges to style.
        style: Font styles to apply, any of "bold", "italic", "underline".
        foreground: Text color as [r, g, b] or [r, g, b, a] floats in 0..1.
        background: Cell fill color as [r, g, b] or [r, g, b, a] floats in 0..1.
        alignment: Alignment keywords, e.g. ["left"], ["center"], ["right"],
            ["top"], ["vcenter"], ["bottom"].
        display_unit: Display unit string applied to the cells, e.g. "mm".
        style_options: How to apply style/alignment — "replace" (default),
            "add", or "remove".
        recompute: Recompute the document afterward. Default True.
    """
    try:
        res = get_parashell_connection().style_spreadsheet_cells(
            doc_name,
            sheet_name,
            targets,
            style,
            foreground,
            background,
            alignment,
            display_unit,
            style_options,
            recompute,
        )
        if not res.get("success"):
            return text_response(f"style_spreadsheet_cells failed: {res.get('error')}")
        styled = res.get("styled", [])
        return text_response(f"Styled {len(styled)} cell(s) in '{sheet_name}'.")
    except Exception as e:
        logger.error(f"style_spreadsheet_cells failed: {e}")
        return text_response(f"style_spreadsheet_cells failed: {e}")


@mcp.tool()
def set_spreadsheet_dimensions(
    ctx: Context,
    doc_name: str,
    sheet_name: str,
    column_widths: dict[str, int] | None = None,
    row_heights: dict[str, int] | None = None,
    recompute: bool = True,
) -> list[TextContent]:
    """Set column widths and row heights in pixels.

    Args:
        doc_name: Document containing the spreadsheet.
        sheet_name: Spreadsheet object name.
        column_widths: Mapping of column letter to width in pixels, e.g. {"A": 120}.
        row_heights: Mapping of row number to height in pixels, e.g. {"1": 30}.
        recompute: Recompute the document afterward. Default True.
    """
    try:
        res = get_parashell_connection().set_spreadsheet_dimensions(
            doc_name, sheet_name, column_widths, row_heights, recompute
        )
        if not res.get("success"):
            return text_response(
                f"set_spreadsheet_dimensions failed: {res.get('error')}"
            )
        return json_response(
            {"columns": res.get("columns", {}), "rows": res.get("rows", {})}
        )
    except Exception as e:
        logger.error(f"set_spreadsheet_dimensions failed: {e}")
        return text_response(f"set_spreadsheet_dimensions failed: {e}")


@mcp.tool()
def merge_spreadsheet_cells(
    ctx: Context,
    doc_name: str,
    sheet_name: str,
    ranges: list[str] | str,
    action: Literal["merge", "split"] = "merge",
    recompute: bool = True,
) -> list[TextContent]:
    """Merge a rectangular range into one logical cell, or split a merged cell.

    Args:
        doc_name: Document containing the spreadsheet.
        sheet_name: Spreadsheet object name.
        ranges: For "merge", one or more ranges like "A1:C1". For "split", the
            top-left cell (or range) of each merged block to split.
        action: "merge" to combine cells, "split" to undo a merge. Default "merge".
        recompute: Recompute the document afterward. Default True.
    """
    try:
        res = get_parashell_connection().merge_spreadsheet_cells(
            doc_name, sheet_name, ranges, action, recompute
        )
        if not res.get("success"):
            return text_response(f"merge_spreadsheet_cells failed: {res.get('error')}")
        applied = res.get("ranges", [])
        return text_response(
            f"{action.capitalize()} applied to {len(applied)} range(s) in "
            f"'{sheet_name}': {', '.join(applied)}"
        )
    except Exception as e:
        logger.error(f"merge_spreadsheet_cells failed: {e}")
        return text_response(f"merge_spreadsheet_cells failed: {e}")


@mcp.tool()
def modify_spreadsheet_structure(
    ctx: Context,
    doc_name: str,
    sheet_name: str,
    operation: Literal[
        "insert_rows", "remove_rows", "insert_columns", "remove_columns"
    ],
    index: str,
    count: int = 1,
    recompute: bool = True,
) -> list[TextContent]:
    """Insert or remove rows and columns, shifting existing cells accordingly.

    Args:
        doc_name: Document containing the spreadsheet.
        sheet_name: Spreadsheet object name.
        operation: One of insert_rows, remove_rows, insert_columns, remove_columns.
        index: For row operations, the row number as a string (e.g. "3"). For
            column operations, the column letter (e.g. "B"). Inserts happen
            before this index.
        count: How many rows or columns to insert or remove. Default 1.
        recompute: Recompute the document afterward. Default True.
    """
    try:
        res = get_parashell_connection().modify_spreadsheet_structure(
            doc_name, sheet_name, operation, index, count, recompute
        )
        if not res.get("success"):
            return text_response(
                f"modify_spreadsheet_structure failed: {res.get('error')}"
            )
        return text_response(
            f"{operation} ({res.get('count')}) at '{res.get('index')}' "
            f"applied to '{sheet_name}'."
        )
    except Exception as e:
        logger.error(f"modify_spreadsheet_structure failed: {e}")
        return text_response(f"modify_spreadsheet_structure failed: {e}")


@mcp.tool()
def import_spreadsheet_csv(
    ctx: Context,
    doc_name: str,
    sheet_name: str,
    file_path: str,
    delimiter: str = "\t",
    recompute: bool = True,
) -> list[TextContent]:
    """Import a delimited text file into a spreadsheet.

    If the named spreadsheet does not exist it is created. Existing cell data is
    overwritten by the imported file.

    Args:
        doc_name: Document to import into.
        sheet_name: Spreadsheet object name. Created if absent.
        file_path: Absolute path to the file to import.
        delimiter: Single-character field delimiter. Default is a tab.
        recompute: Recompute the document afterward. Default True.
    """
    try:
        res = get_parashell_connection().import_spreadsheet_csv(
            doc_name, sheet_name, file_path, delimiter, recompute
        )
        if not res.get("success"):
            return text_response(f"import_spreadsheet_csv failed: {res.get('error')}")
        return text_response(
            f"Imported '{res.get('file')}' into spreadsheet '{res.get('sheet_name')}'."
        )
    except Exception as e:
        logger.error(f"import_spreadsheet_csv failed: {e}")
        return text_response(f"import_spreadsheet_csv failed: {e}")


@mcp.tool()
def export_spreadsheet_csv(
    ctx: Context,
    doc_name: str,
    sheet_name: str,
    file_path: str,
    delimiter: str = "\t",
) -> list[TextContent]:
    """Export a spreadsheet's cells to a delimited text file.

    Args:
        doc_name: Document containing the spreadsheet.
        sheet_name: Spreadsheet object name.
        file_path: Absolute path of the file to write. Parent directories are created.
        delimiter: Single-character field delimiter. Default is a tab.
    """
    try:
        res = get_parashell_connection().export_spreadsheet_csv(
            doc_name, sheet_name, file_path, delimiter
        )
        if not res.get("success"):
            return text_response(f"export_spreadsheet_csv failed: {res.get('error')}")
        return text_response(
            f"Exported spreadsheet '{sheet_name}' to '{res.get('file')}'."
        )
    except Exception as e:
        logger.error(f"export_spreadsheet_csv failed: {e}")
        return text_response(f"export_spreadsheet_csv failed: {e}")


def asset_creation_strategy() -> str:
    return ASSET_CREATION_STRATEGY


def _validate_host(value: str) -> str:
    if validators.ipv4(value) or validators.ipv6(value) or validators.hostname(value):
        return value
    raise argparse.ArgumentTypeError(
        f"Invalid host: '{value}'. Must be a valid IP address or hostname."
    )


def main():
    _configure_standalone_logging()
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--only-text-feedback", action="store_true", help="Only return text feedback"
    )
    parser.add_argument(
        "--host",
        type=_validate_host,
        default=None,
        help="Override the Parashell RPC host (defaults to secure discovery)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Override the Parashell RPC port (defaults to secure discovery)",
    )
    parser.add_argument(
        "--token",
        default=None,
        help="Override the Parashell RPC auth token (defaults to secure discovery)",
    )
    args = parser.parse_args()
    state.only_text_feedback = args.only_text_feedback
    state.rpc_host = args.host
    state.rpc_port = args.port
    state.rpc_token = args.token
    logger.info(f"Only text feedback: {state.only_text_feedback}")
    if state.rpc_host and state.rpc_port and state.rpc_token:
        logger.info(
            f"Using explicit Parashell RPC endpoint at: {state.rpc_host}:{state.rpc_port}"
        )
    else:
        logger.info("Using secure discovery to locate the Parashell RPC server")
    import bridge_prompts

    bridge_prompts.register()
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
