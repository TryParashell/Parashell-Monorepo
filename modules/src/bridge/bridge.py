import argparse
import ast
import base64
import importlib
import io
import json
import logging
import os
import pkgutil
import re
import sys
import urllib.error
import urllib.request
import xmlrpc.client  # nosec B411 - XML-RPC is used only for the local authenticated bridge transport.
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
_observer_url: str | None = None
_observer_tool_whitelist: frozenset[str] | None = None
_observer_tool_whitelist_resolved = False

OBSERVER_OUTPUT_THRESHOLD = 3072
_OBSERVER_LOOKING_FOR_MIN_WORDS = 3
_OBSERVER_LOOKING_FOR_MAX_WORDS = 50
_OBSERVER_LOOKING_FOR_DISALLOWED = re.compile(r"[^a-z0-9 *]")
LOOKING_FOR_PARAM_DESCRIPTION = "Mandatory. What you need out of this tool's output, literally as direct as possible, MUST be between 3-50 words exact, no punctuation or capitalisation."


def _get_cortex_url() -> str:
    global _cortex_url
    if _cortex_url is None:
        _cortex_url = discovery.discover_cortex_url()
    return _cortex_url


def _get_observer_url() -> str:
    global _observer_url
    if _observer_url is None:
        _observer_url = discovery.discover_observer_url()
    return _observer_url


def _get_observer_tool_whitelist() -> frozenset[str]:
    global _observer_tool_whitelist, _observer_tool_whitelist_resolved
    if not _observer_tool_whitelist_resolved:
        _observer_tool_whitelist = discovery.discover_observer_tool_whitelist()
        _observer_tool_whitelist_resolved = True
    return _observer_tool_whitelist


def _tool_uses_observer(name: object) -> bool:
    whitelist = _get_observer_tool_whitelist()
    return isinstance(name, str) and name in whitelist


def _observer_workos_access_token() -> str | None:
    try:
        import auth_core

        return auth_core.valid_access_token()
    except Exception:
        return None


def _normalize_looking_for(value: str) -> str:
    return " ".join(value.split())


def _looking_for_error(value: object) -> str | None:
    if not isinstance(value, str):
        return (
            "The 'lookingFor' field is required. Provide '*' for a whole-output "
            "summary, or 3 to 50 lowercase words with no punctuation describing "
            "what you need."
        )
    collapsed = _normalize_looking_for(value)
    if not collapsed:
        return (
            "The 'lookingFor' field is required and cannot be empty. Provide '*' "
            "or 3 to 50 lowercase words with no punctuation."
        )
    if collapsed == "*":
        return None
    if _OBSERVER_LOOKING_FOR_DISALLOWED.search(collapsed):
        return (
            "The 'lookingFor' field must be lowercase words with no punctuation, "
            "or '*'. Rewrite it and try again."
        )
    count = len(collapsed.split())
    if (
        count < _OBSERVER_LOOKING_FOR_MIN_WORDS
        or count > _OBSERVER_LOOKING_FOR_MAX_WORDS
    ):
        return (
            f"The 'lookingFor' field must be '*' or between "
            f"{_OBSERVER_LOOKING_FOR_MIN_WORDS} and "
            f"{_OBSERVER_LOOKING_FOR_MAX_WORDS} words, but got {count}. Rewrite it "
            "and try again."
        )
    return None


def _observer_summarize(text: str, looking_for: str) -> str | None:
    try:
        observer_url = _get_observer_url()
    except Exception as e:
        logger.error(
            "Observer endpoint resolution failed (is service 'obs' in HostControl?): %s",
            e,
        )
        return None
    token = _observer_workos_access_token()
    if not token:
        logger.warning(
            "Observer skipped: no signed-in Parashell user token; cannot call %s",
            observer_url,
        )
        return None
    logger.info("Observer: POST %s/ (%d chars)", observer_url, len(text))
    encoded = base64.b64encode(text.encode("utf-8")).decode("ascii")
    payload = json.dumps({"c": encoded, "l": looking_for}).encode("utf-8")
    request = urllib.request.Request(
        observer_url + "/",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": "Bearer " + token,
            "User-Agent": discovery.BRIDGE_USER_AGENT,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(
            request, timeout=60, context=discovery.verifying_ssl_context()
        ) as resp:
            result = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        logger.error(f"Observer request failed: {e}")
        return None
    markdown = result.get("md") if isinstance(result, dict) else None
    if not isinstance(markdown, str) or not markdown.strip():
        return None
    return markdown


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
    return text_response(
        json.dumps(data, ensure_ascii=False, separators=(",", ":"), default=str)
    )


_DEFAULT_TOOL_OUTPUT_BUDGET = 24000

TOOL_OUTPUT_BUDGETS: dict[str, int] = {
    "get_objects": 24000,
    "get_object": 16000,
    "get_sketch": 20000,
    "get_world_state": 40000,
}


def _budget_notice(tool_name: str) -> str:
    hints = {
        "get_objects": (
            "Output truncated to conserve context. Narrow the read: call "
            "get_object for a specific object, get_sketch for sketch detail, or "
            "get_world_state(no_vp=True) for a lightweight scan."
        ),
        "get_object": (
            "Output truncated to conserve context. This object has very large "
            "properties; use execute_code to read only the specific fields you need."
        ),
        "get_sketch": (
            "Output truncated to conserve context. This sketch is very large; use "
            "execute_code to read only the geometry or constraints you need."
        ),
        "get_world_state": (
            "Output truncated to conserve context. Narrow the read: pass doc_name, "
            "lower max_objects, set no_vp=True, or call get_world_state(delta=True) "
            "to receive only what changed since the last snapshot."
        ),
    }
    return "\n\n[" + hints.get(tool_name, "Output truncated to conserve context.") + "]"


def apply_output_budget(response: ToolResponse, tool_name: str) -> ToolResponse:
    budget = TOOL_OUTPUT_BUDGETS.get(tool_name, _DEFAULT_TOOL_OUTPUT_BUDGET)
    if budget <= 0:
        return response

    text_indices = [
        i
        for i, part in enumerate(response)
        if isinstance(part, TextContent) and isinstance(part.text, str)
    ]
    total = sum(len(response[i].text) for i in text_indices)
    if total <= budget:
        return response

    notice = _budget_notice(tool_name)
    remaining = max(0, budget - len(notice))
    result: ToolResponse = list(response)
    consumed = 0
    truncated_applied = False
    for i in text_indices:
        text = result[i].text
        if consumed >= remaining:
            new_text = ""
        elif consumed + len(text) <= remaining:
            new_text = text
            consumed += len(text)
        else:
            keep = remaining - consumed
            new_text = text[:keep]
            consumed = remaining
            if not truncated_applied:
                new_text += notice
                truncated_applied = True
        result[i] = TextContent(type="text", text=new_text)

    if not truncated_applied and text_indices:
        last = text_indices[-1]
        result[last] = TextContent(type="text", text=result[last].text + notice)

    return [
        part
        for part in result
        if not (isinstance(part, TextContent) and part.text == "")
    ]


def route_through_observer(response: ToolResponse, looking_for: str) -> ToolResponse:
    text_indices = [
        i
        for i, part in enumerate(response)
        if isinstance(part, TextContent) and isinstance(part.text, str)
    ]
    total = sum(len(response[i].text) for i in text_indices)
    if total <= OBSERVER_OUTPUT_THRESHOLD:
        return response
    combined = "\n".join(response[i].text for i in text_indices)
    logger.info(
        "Observer: routing %d chars (threshold %d, lookingFor=%r)",
        total,
        OBSERVER_OUTPUT_THRESHOLD,
        looking_for,
    )
    markdown = _observer_summarize(combined, looking_for)
    if markdown is None:
        logger.warning(
            "Observer: no markdown returned; passing original %d chars through", total
        )
        return response
    logger.info("Observer: condensed %d chars into %d chars", total, len(markdown))
    rebuilt: ToolResponse = [TextContent(type="text", text=markdown)]
    for part in response:
        if not (isinstance(part, TextContent) and isinstance(part.text, str)):
            rebuilt.append(part)
    return rebuilt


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
        try:
            transport = getattr(self.server, "_ServerProxy__transport", None)
            close = getattr(transport, "close", None)
            if callable(close):
                close()
        except Exception as e:
            logger.debug(f"Ignoring Parashell disconnect cleanup error: {e}")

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
        self,
        code: str,
        tag: str = "",
        reason: str = "",
        expected_action: str = "",
        unsafe: bool = True,
        non_parametric: bool = False,
    ) -> dict[str, Any]:
        return self.server.request_code_approval(
            code, tag, reason, expected_action, unsafe, non_parametric
        )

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
        soft_timeout: float | None = None,
        async_threshold: float | None = None,
    ) -> dict[str, Any]:
        return self.server.recompute_document(
            doc_name, force, clear_redo, soft_timeout, async_threshold
        )

    def recompute_status(self, job_id: str) -> dict[str, Any]:
        return self.server.recompute_status(job_id)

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
        no_vp: bool = False,
        delta: bool = False,
    ) -> dict[str, Any]:
        return self.server.get_world_state(
            doc_name, include_feature_tree, include_geometry, max_objects, no_vp, delta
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

    def make_padded_rectangle(
        self, doc_name: str, params: dict[str, Any], recompute: bool
    ) -> dict[str, Any]:
        return self.server.make_padded_rectangle(doc_name, params, recompute)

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


_mcp_tool = mcp.tool


def _tool_text_only(*args: Any, **kwargs: Any):
    kwargs.setdefault("structured_output", False)
    return _mcp_tool(*args, **kwargs)


mcp.tool = _tool_text_only


def _inject_looking_for_into_tools(server: FastMCP) -> None:
    tool_manager = getattr(server, "_tool_manager", None)
    if tool_manager is None or not hasattr(tool_manager, "list_tools"):
        return
    for tool in tool_manager.list_tools():
        if not _tool_uses_observer(getattr(tool, "name", None)):
            continue
        params = tool.parameters
        if not isinstance(params, dict):
            continue
        properties = params.setdefault("properties", {})
        if not isinstance(properties, dict):
            continue
        if "lookingFor" not in properties:
            properties["lookingFor"] = {
                "type": "string",
                "title": "Looking For",
                "description": LOOKING_FOR_PARAM_DESCRIPTION,
            }
        required = params.setdefault("required", [])
        if isinstance(required, list) and "lookingFor" not in required:
            required.append("lookingFor")


_observer_dispatch_installed = False


def _install_observer_dispatch(server: FastMCP) -> None:
    global _observer_dispatch_installed
    low_level = getattr(server, "_mcp_server", None)
    original_call_tool = getattr(server, "call_tool", None)
    if low_level is None or not callable(original_call_tool):
        logger.warning(
            "Observer dispatch NOT installed: FastMCP is missing _mcp_server or "
            "call_tool; large tool outputs will not be routed to Observer"
        )
        return

    from mcp.types import CallToolResult

    @low_level.call_tool(validate_input=False)
    async def _call_tool_with_observer(name, arguments):
        if not _tool_uses_observer(name):
            return await original_call_tool(name, dict(arguments or {}))
        args = dict(arguments or {})
        raw_looking_for = args.pop("lookingFor", None)
        error = _looking_for_error(raw_looking_for)
        if error is not None:
            return CallToolResult(
                content=[TextContent(type="text", text=error)], isError=False
            )
        looking_for = _normalize_looking_for(raw_looking_for)
        result = await original_call_tool(name, args)
        try:
            if isinstance(result, tuple) and len(result) == 2:
                unstructured, structured = result
                if isinstance(unstructured, list):
                    return (
                        route_through_observer(unstructured, looking_for),
                        structured,
                    )
                return result
            if isinstance(result, list):
                return route_through_observer(result, looking_for)
        except Exception as e:
            logger.error(f"Observer routing failed: {e}")
        return result

    _observer_dispatch_installed = True


_install_observer_dispatch(mcp)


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


FROZEN_CONTROL_APIS = (
    "Part.make*",
    "Part.makeWedge",
    "Part.makeFilledFace",
    "Part.makeCompound",
    "Part.makeSweepSurface",
    "Part.show",
    "Part.getShape",
    "Part.Shape().common",
    "Part.Shape().complement",
    "Part.Shape().copy",
    "Part.Shape().cut",
    "Part.Shape().distToShape",
    "Part.Shape().extrude",
    "Part.Shape().fuse",
    "Part.Shape().oldFuse",
    "Part.Shape().multiFuse",
    "Part.Shape().generalFuse",
    "Part.Shape().removeSplitter",
    "Part.Shape().mirror",
    "Part.Shape().reverse",
    "Part.Shape().revolve",
    "Part.Shape().rotate",
    "Part.Shape().scale",
    "Part.Shape().section",
    "Part.Shape().sewShape",
    "Part.Shape().tessellate",
    "Part.Shape().toNurbs",
    "Part.Shape().transformGeometry",
    "Part.Shape().transformShape",
    "Part.Shape().translate",
    "Part.Shape().project",
    "Part.Shape().cast_to_shape",
    "Part.Shape().makeFillet",
    "Part.Shape().makeChamfer",
    "Part.Shape().makeOffset",
    "Part.Shape().makeOffsetShape",
    "Part.Shape().makePipe",
    "Part.Shape().makePipeShell",
    "Part.Shape().makeThickness",
    "Part.Shape().makeShapeFromMesh",
    "Part.Shape().makeParallelProjection",
    "Part.Shape().makePerspectiveProjection",
    "Part.Shape().makeHomogenousWires",
    "Part.Vertex",
    "Part.LineSegment().toShape",
    "Part.Circle().toShape",
    "Part.Ellipse().toShape",
    "Part.BSplineCurve().toShape",
    "Part.Wire",
    "Part.Face",
    "Part.Shell",
    "Part.Solid",
    "Part.CompSolid",
    "Part.Compound",
    'doc.addObject("Part::Feature", *)',
    'doc.addObject("Part::FeatureExt", *)',
    "Mesh.create*",
    "Mesh.Mesh",
    "Mesh.Mesh().addFacet",
    "Mesh.Mesh().addFacets",
    "Mesh.Mesh().addPoints",
    "Mesh.Mesh().unite",
    "Mesh.Mesh().intersect",
    "Mesh.Mesh().difference",
    "Mesh.Mesh().scale",
    "Mesh.Mesh().translate",
    "Mesh.Mesh().rotate",
    "Mesh.Mesh().transform",
    "Mesh.Mesh().flipNormals",
    "Mesh.Mesh().harmonizeNormals",
    "Mesh.Mesh().offset",
    "Mesh.Mesh().crossSections",
    "Mesh.Mesh().splitFacet",
    "Mesh.Mesh().fixIndices",
    "Mesh.Mesh().removeFacets",
    "Mesh.Mesh().foraminate",
    "Mesh.Mesh().nearestFacetOnRay",
    "Mesh.Mesh().write",
    "Mesh.show",
    "Mesh.Mesh().read",
    "MeshPart.meshFromShape",
    "MeshPart.projectShapeOnMesh",
    "MeshPart.wireFromSegment",
    "MeshPart.findSectionParameters",
    "MeshPart.loftOnCurve",
    'doc.addObject("Mesh::Feature", *)',
    'App.Document.addObject("Part::Feature", ...)',
    'App.Document.addObject("Part::FeatureExt", ...)',
    'App.Document.addObject("Part::CustomFeature", ...)',
    'App.Document.addObject("Mesh::Feature", ...)',
    'App.Document.addObject("Mesh::FeatureCustom", ...)',
    'App.Document.addObject("Points::Feature", ...)',
    'App.Document.addObject("Points::Structured", ...)',
    'App.Document.addObject("Points::FeatureCustom", ...)',
    'App.Document.addObject("Points::StructuredCustom", ...)',
    "Part.cast_to_shape",
    "Part.__toPythonOCC__",
    "Part.__fromPythonOCC__",
    "Part.Shape",
    "Part.Shape.*",
    "Part.Vertex.*",
    "Part.Edge",
    "Part.Edge.*",
    "Part.Wire.*",
    "Part.Face.*",
    "Part.Shell.*",
    "Part.Solid.*",
    "Part.CompSolid.*",
    "Part.Compound.*",
    "Part.Plane",
    "Part.Plane.*",
    "Part.Cylinder",
    "Part.Cylinder.*",
    "Part.Cone",
    "Part.Cone.*",
    "Part.Sphere",
    "Part.Sphere.*",
    "Part.Toroid",
    "Part.Toroid.*",
    "Part.BezierSurface",
    "Part.BezierSurface.*",
    "Part.BSplineSurface",
    "Part.BSplineSurface.*",
    "Part.OffsetSurface",
    "Part.OffsetSurface.*",
    "Part.PlateSurface",
    "Part.PlateSurface.*",
    "Part.RectangularTrimmedSurface",
    "Part.RectangularTrimmedSurface.*",
    "Part.SurfaceOfExtrusion",
    "Part.SurfaceOfExtrusion.*",
    "Part.SurfaceOfRevolution",
    "Part.SurfaceOfRevolution.*",
    "Part.BRepFeat.*",
    "Part.BRepOffsetAPI.*",
    "Part.ChFi2d.*",
    "Part.Geom2d.*",
    "Part.GeomPlate.*",
    "Part.HLRBRep.*",
    "Part.ShapeUpgrade.*",
    "Part.ShapeFix.sameParameter",
    "Part.ShapeFix.encodeRegularity",
    "Part.ShapeFix.removeSmallEdges",
    "Part.ShapeFix.fixVertexPosition",
    "Part.ShapeFix.Root",
    "Part.ShapeFix.Root.*",
    "Part.ShapeFix.Edge",
    "Part.ShapeFix.Edge.*",
    "Part.ShapeFix.Face",
    "Part.ShapeFix.Face.*",
    "Part.ShapeFix.Shape",
    "Part.ShapeFix.Shape.*",
    "Part.ShapeFix.Shell",
    "Part.ShapeFix.Shell.*",
    "Part.ShapeFix.Solid",
    "Part.ShapeFix.Solid.*",
    "Part.ShapeFix.Wire",
    "Part.ShapeFix.Wire.*",
    "Part.ShapeFix.Wireframe",
    "Part.ShapeFix.Wireframe.*",
    "Part.ShapeFix.WireVertex",
    "Part.ShapeFix.WireVertex.*",
    "Part.ShapeFix.EdgeConnect",
    "Part.ShapeFix.EdgeConnect.*",
    "Part.ShapeFix.FaceConnect",
    "Part.ShapeFix.FaceConnect.*",
    "Part.ShapeFix.FixSmallFace",
    "Part.ShapeFix.FixSmallFace.*",
    "Part.ShapeFix.FixSmallSolid",
    "Part.ShapeFix.FixSmallSolid.*",
    "Part.ShapeFix.FreeBounds",
    "Part.ShapeFix.FreeBounds.*",
    "Part.ShapeFix.ShapeTolerance",
    "Part.ShapeFix.ShapeTolerance.*",
    "Part.ShapeFix.SplitCommonVertex",
    "Part.ShapeFix.SplitCommonVertex.*",
    "Part.ShapeFix.SplitTool",
    "Part.ShapeFix.SplitTool.*",
    "BOPTools.GeneralFuseResult.GeneralFuseResult",
    "BOPTools.GeneralFuseResult.GeneralFuseResult.*",
    "BOPTools.GeneralFuseResult.GeneralFuseReturnBuilder",
    "BOPTools.GeneralFuseResult.GeneralFuseReturnBuilder.*",
    "BOPTools.SplitAPI.booleanFragments",
    "BOPTools.SplitAPI.slice",
    "BOPTools.SplitAPI.xor",
    "BOPTools.JoinAPI.connect",
    "BOPTools.JoinAPI.connect_legacy",
    "BOPTools.JoinAPI.embed_legacy",
    "BOPTools.JoinAPI.cutout_legacy",
    "BOPTools.ShapeMerge.mergeSolids",
    "BOPTools.ShapeMerge.mergeShells",
    "BOPTools.ShapeMerge.mergeWires",
    "BOPTools.ShapeMerge.mergeVertices",
    "BOPTools.ShapeMerge.mergeShapes",
    "MakeBottle.makeBottle",
    "MakeBottle.makeBoreHole",
    "BasicShapes.Shapes.makeTube",
    "BasicShapes.Utils.makeCompoundFromPoints",
    "BasicShapes.Utils.showCompoundFromPoints",
    "ShapeDraft.shapify",
    "draftutils.utils.shapify",
    "draftgeoutils.general.edg",
    "DraftGeomUtils.edg",
    "draftgeoutils.edges.orientEdge",
    "DraftGeomUtils.orientEdge",
    "draftgeoutils.edges.invert",
    "DraftGeomUtils.invert",
    "draftgeoutils.arcs.arcFrom2Pts",
    "DraftGeomUtils.arcFrom2Pts",
    "draftgeoutils.arcs.arcFromSpline",
    "DraftGeomUtils.arcFromSpline",
    "draftgeoutils.circle_inversion.circleInversion",
    "DraftGeomUtils.circleInversion",
    "draftgeoutils.circles.getCircleFromSpline",
    "DraftGeomUtils.getCircleFromSpline",
    "draftgeoutils.circles.circlefrom1Line2Points",
    "DraftGeomUtils.circlefrom1Line2Points",
    "draftgeoutils.circles.circlefrom2Lines1Point",
    "DraftGeomUtils.circlefrom2Lines1Point",
    "draftgeoutils.circles.circleFrom2LinesRadius",
    "DraftGeomUtils.circleFrom2LinesRadius",
    "draftgeoutils.circles.circleFrom3LineTangents",
    "DraftGeomUtils.circleFrom3LineTangents",
    "draftgeoutils.circles.circleFromPointLineRadius",
    "DraftGeomUtils.circleFromPointLineRadius",
    "draftgeoutils.circles.circleFrom2PointsRadius",
    "DraftGeomUtils.circleFrom2PointsRadius",
    "draftgeoutils.circles_apollonius.*",
    "DraftGeomUtils.outerSoddyCircle",
    "DraftGeomUtils.innerSoddyCircle",
    "DraftGeomUtils.circleFrom3CircleTangents",
    "draftgeoutils.faces.concatenate",
    "DraftGeomUtils.concatenate",
    "draftgeoutils.faces.bind",
    "DraftGeomUtils.bind",
    "draftgeoutils.faces.cleanFaces",
    "DraftGeomUtils.cleanFaces",
    "draftgeoutils.faces.removeSplitter",
    "DraftGeomUtils.removeSplitter",
    "draftgeoutils.fillets.*",
    "DraftGeomUtils.fillet*",
    "draftgeoutils.intersections.connect",
    "DraftGeomUtils.connect",
    "draftgeoutils.intersections.angleBisection",
    "DraftGeomUtils.angleBisection",
    "draftgeoutils.offsets.pocket2d",
    "DraftGeomUtils.pocket2d",
    "draftgeoutils.offsets.offset",
    "DraftGeomUtils.offset",
    "draftgeoutils.offsets.offsetWire",
    "DraftGeomUtils.offsetWire",
    "draftgeoutils.wires.findWires",
    "DraftGeomUtils.findWires",
    "draftgeoutils.wires.findWiresOld2",
    "DraftGeomUtils.findWiresOld2",
    "draftgeoutils.wires.flattenWire",
    "DraftGeomUtils.flattenWire",
    "draftgeoutils.wires.superWire",
    "DraftGeomUtils.superWire",
    "draftgeoutils.wires.curvetowire",
    "DraftGeomUtils.curvetowire",
    "draftgeoutils.wires.curvetosegment",
    "DraftGeomUtils.curvetosegment",
    "draftgeoutils.wires.rebaseWire",
    "DraftGeomUtils.rebaseWire",
    "draftgeoutils.wires.removeInterVertices",
    "DraftGeomUtils.removeInterVertices",
    "draftgeoutils.wires.cleanProjection",
    "DraftGeomUtils.cleanProjection",
    "draftgeoutils.wires.tessellateProjection",
    "DraftGeomUtils.tessellateProjection",
    "draftgeoutils.wires.get_extended_wire",
    "DraftGeomUtils.get_extended_wire",
    "draftgeoutils.geo_arrays.get_twisted_array_shape",
    "draftgeoutils.geo_arrays.get_twisted_bridge_shape",
    "draftgeoutils.geo_arrays.create_frames",
    "draftgeoutils.geo_arrays.make_*",
    "SVGPath.FaceTreeNode",
    "SVGPath.FaceTreeNode.*",
    "SVGPath.SvgPathElement",
    "SVGPath.SvgPathElement.*",
    "SVGPath.SvgPathParser",
    "SVGPath.SvgPathParser.*",
    "Mesh.Mesh.*",
    "Mesh.MeshPoint",
    "Mesh.MeshPoint.*",
    "Mesh.Edge",
    "Mesh.Edge.*",
    "Mesh.Facet",
    "Mesh.Facet.*",
    "MeshPart.projectPointsOnMesh",
    "MeshPart.wireFromMesh",
    "Points.show",
    "Points.Points",
    "Points.Points.*",
    "pointscommands.commands.make_points_from_geometry",
    "Arch.makeFace",
    "Arch.closeHole",
    "Arch.getCutVolume",
    "Arch.getShapeFromMesh",
    "Arch.meshToShape",
    "Arch.removeCurves",
    "Arch.splitMesh",
    "Arch.makeCompoundFromSelected",
    "ArchCommands.makeFace",
    "ArchCommands.closeHole",
    "ArchCommands.getCutVolume",
    "ArchCommands.getShapeFromMesh",
    "ArchCommands.meshToShape",
    "ArchCommands.removeCurves",
    "ArchCommands.splitMesh",
    "ArchCommands.makeCompoundFromSelected",
    "OpenSCAD2Dgeom.Overlappingfaces.makeshape",
    "OpenSCAD2Dgeom.edgestowires",
    "OpenSCAD2Dgeom.subtractfaces",
    "OpenSCAD2Dgeom.fusefaces",
    "OpenSCAD2Dgeom.edgestofaces",
    "OpenSCAD2Dgeom.superWireReverse",
    "OpenSCAD2Dgeom.importDXFface",
    "OpenSCADUtils.mirrormesh",
    "OpenSCADUtils.scalemesh",
    "OpenSCADUtils.resizemesh",
    "OpenSCADUtils.callopenscadmeshstring",
    "OpenSCADUtils.meshopinline",
    "OpenSCADUtils.meshoptempfile",
    "OpenSCADUtils.meshoponobjs",
    "OpenSCADUtils.process2D_ObjectsViaOpenSCADShape",
    "OpenSCADUtils.process2D_ObjectsViaOpenSCAD",
    "OpenSCADUtils.process3D_ObjectsViaOpenSCADShape",
    "OpenSCADUtils.process3D_ObjectsViaOpenSCAD",
    "OpenSCADUtils.process_ObjectsViaOpenSCADShape",
    "OpenSCADUtils.process_ObjectsViaOpenSCAD",
    "OpenSCADUtils.applyPlacement",
    "OpenSCADFeatures.makeSurfaceVolume",
    "importSVG.transformCopyShape",
)

frozen_control = frozenset(FROZEN_CONTROL_APIS)

FROZEN_CONTROL_DENIAL = (
    "Code contains APIs that lead to static meshes/dumb geometry, retry when "
    "you give a fuck about creating parametric files."
)


def _classify_frozen_control_entry(
    api: str,
) -> tuple[str, object]:
    entry = api.strip()
    add_object = re.search(r'\.addObject\(\s*["\']([^"\']+)["\']', entry)
    if add_object is not None:
        type_id = re.escape(add_object.group(1))
        return ("regex", re.compile(r'\.addObject\s*\(\s*["\']' + type_id + r'["\']'))
    if "()." in entry:
        return ("method", entry.split("().")[-1].replace("()", ""))
    if entry.endswith(".*"):
        return ("regex", re.compile(r"\b" + re.escape(entry[:-2]) + r"\.\w+\s*\("))
    if entry.endswith("*"):
        return ("regex", re.compile(r"\b" + re.escape(entry[:-1]) + r"\w*\s*\("))
    return ("regex", re.compile(r"\b" + re.escape(entry) + r"\s*\("))


def _compile_frozen_control(
    apis: frozenset[str],
) -> tuple[tuple[re.Pattern[str], ...], frozenset[str]]:
    regex_patterns: list[re.Pattern[str]] = []
    method_names: set[str] = set()
    for api in apis:
        kind, value = _classify_frozen_control_entry(api)
        if kind == "regex":
            regex_patterns.append(value)
        else:
            method_names.add(value)
    return tuple(regex_patterns), frozenset(method_names)


_FROZEN_CONTROL_REGEX_PATTERNS, _FROZEN_CONTROL_METHOD_NAMES = _compile_frozen_control(
    frozen_control
)

_FROZEN_CONTROL_SOURCE_ROOTS = frozenset({"Part", "Mesh", "MeshPart"})
_FROZEN_CONTROL_SHAPE_ATTRS = frozenset({"Shape", "Mesh"})


def _frozen_control_attr_root(node: ast.AST) -> str | None:
    current = node
    while isinstance(current, ast.Attribute):
        current = current.value
    return current.id if isinstance(current, ast.Name) else None


def _is_part_or_mesh_source(node: ast.AST, tainted: set[str]) -> bool:
    if isinstance(node, ast.Name):
        return node.id in tainted
    if isinstance(node, ast.Attribute):
        return node.attr in _FROZEN_CONTROL_SHAPE_ATTRS
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        if _frozen_control_attr_root(node.func) in _FROZEN_CONTROL_SOURCE_ROOTS:
            return True
        if node.func.attr in _FROZEN_CONTROL_METHOD_NAMES:
            return _is_part_or_mesh_source(node.func.value, tainted)
    return False


def _collect_frozen_control_assignments(
    tree: ast.AST,
) -> list[tuple[list[str], ast.AST]]:
    assignments: list[tuple[list[str], ast.AST]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if names:
                assignments.append((names, node.value))
        elif isinstance(node, ast.AnnAssign):
            if isinstance(node.target, ast.Name) and node.value is not None:
                assignments.append(([node.target.id], node.value))
        elif isinstance(node, ast.NamedExpr) and isinstance(node.target, ast.Name):
            assignments.append(([node.target.id], node.value))
    return assignments


def _frozen_control_instance_method_violation(code: str) -> bool:
    if not _FROZEN_CONTROL_METHOD_NAMES:
        return False
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return False
    assignments = _collect_frozen_control_assignments(tree)
    tainted: set[str] = set()
    changed = True
    while changed:
        changed = False
        for names, value in assignments:
            if _is_part_or_mesh_source(value, tainted):
                for name in names:
                    if name not in tainted:
                        tainted.add(name)
                        changed = True
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in _FROZEN_CONTROL_METHOD_NAMES
            and _is_part_or_mesh_source(node.func.value, tainted)
        ):
            return True
    return False


def frozen_control_violation(code: str) -> bool:
    if not isinstance(code, str):
        return False
    if any(pattern.search(code) for pattern in _FROZEN_CONTROL_REGEX_PATTERNS):
        return True
    return _frozen_control_instance_method_violation(code)


def _describe_cortex_flags(unsafe: bool, non_parametric: bool) -> str:
    if unsafe and non_parametric:
        return "a security risk and a non-parametric modeling issue"
    if unsafe:
        return "a security risk"
    if non_parametric:
        return "a non-parametric modeling issue"
    return ""


def _run_approved_code(
    code: str, tag: str, transaction_id: str, flag_description: str = ""
) -> list[TextContent | ImageContent]:
    try:
        parashell = get_parashell_connection()
        autosave_res = parashell.autosave()
        autosave_summary = _format_autosave_summary(autosave_res)
        res = parashell.execute_code(code, transaction_id)
        screenshot = parashell.get_active_screenshot()
        if res["success"]:
            tag_suffix = f", {tag}" if tag else ""
            prefix = (
                f"Cortex flagged this as {flag_description} and the user "
                f"acknowledged with APPROVE{tag_suffix}\n"
                if flag_description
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


def asset_creation_strategy() -> str:
    return ASSET_CREATION_STRATEGY


def _validate_host(value: str) -> str:
    if validators.ipv4(value) or validators.ipv6(value) or validators.hostname(value):
        return value
    raise argparse.ArgumentTypeError(
        f"Invalid host: '{value}'. Must be a valid IP address or hostname."
    )


_BRIDGE_DIR = os.path.dirname(os.path.abspath(__file__))
_TOOLS_DIR = os.path.join(_BRIDGE_DIR, "tools")
_tools_loaded = False


def _discover_importable_modules(directory: str) -> list[str]:
    importlib.invalidate_caches()
    return sorted(
        info.name
        for info in pkgutil.iter_modules([directory])
        if not info.name.startswith("_")
    )


def _is_foreign_binary_import_error(exc: ImportError, name: str) -> bool:
    return exc.name is None or exc.name == name


def _load_tools() -> None:
    global _tools_loaded
    if _tools_loaded:
        return
    if not os.path.isdir(_TOOLS_DIR):
        _tools_loaded = True
        return
    if _TOOLS_DIR not in sys.path:
        sys.path.insert(0, _TOOLS_DIR)
    for name in _discover_importable_modules(_TOOLS_DIR):
        try:
            importlib.import_module(name)
        except ImportError as exc:
            if _is_foreign_binary_import_error(exc, name):
                logger.info(
                    "Skipping foreign-platform Bridge tool binary '%s': %s", name, exc
                )
                continue
            raise
    _tools_loaded = True


def main():
    _configure_standalone_logging()
    logger.info(
        "Observer dispatch installed: %s (routing tool outputs over %d chars)",
        _observer_dispatch_installed,
        OBSERVER_OUTPUT_THRESHOLD,
    )
    try:
        logger.info("Observer endpoint resolved: %s", _get_observer_url())
    except Exception as e:
        logger.warning(
            "Observer endpoint NOT resolvable at startup (service 'obs' in "
            "HostControl): %s",
            e,
        )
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
    _load_tools()
    import acs

    acs.register()
    _inject_looking_for_into_tools(mcp)
    mcp.run(transport="stdio")


_load_tools()
_inject_looking_for_into_tools(mcp)


if __name__ == "__main__":
    main()
