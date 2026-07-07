import json
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import (
    apply_output_budget,
    get_parashell_connection,
    logger,
    mcp,
    text_response,
)

_OBJECT_TABLE_HEADER = "name | label | cat | vis | pos | dims | vol | issues"


def _fmt_g(value) -> str:
    if isinstance(value, bool):
        return "-"
    if isinstance(value, (int, float)):
        return f"{value:.3g}"
    return "-"


def _pos_str(entry: dict) -> str:
    placement = entry.get("placement") or {}
    position = placement.get("position")
    if isinstance(position, (list, tuple)) and len(position) == 3:
        return ",".join(_fmt_g(v) for v in position)
    return "-"


def _dims_str(entry: dict) -> str:
    geometry = entry.get("geometry") or {}
    bbox = geometry.get("bbox") or {}
    if not isinstance(bbox, dict) or "x_length" not in bbox:
        return "-"
    return "x".join(_fmt_g(bbox.get(k)) for k in ("x_length", "y_length", "z_length"))


def _object_row(entry: dict) -> str:
    geometry = entry.get("geometry") or {}
    issues = entry.get("issues") or []
    return " | ".join(
        [
            str(entry.get("name", "")),
            str(entry.get("label", "")),
            str(entry.get("category", "")),
            "1" if entry.get("visible") else "0",
            _pos_str(entry),
            _dims_str(entry),
            _fmt_g(geometry.get("volume")),
            ";".join(str(i) for i in issues) if issues else "-",
        ]
    )


def _object_table(objects: list[dict]) -> list[str]:
    if not objects:
        return ["  (no objects)"]
    return [f"  {_OBJECT_TABLE_HEADER}"] + [f"  {_object_row(o)}" for o in objects]


def _body_lines(bodies: list[dict]) -> list[str]:
    lines: list[str] = []
    for body in bodies:
        chain = ">".join(n.get("name", "") for n in body.get("feature_chain", []))
        lines.append(
            f"  body {body.get('label')} ({body.get('name')}): "
            f"tip={body.get('tip')} features={body.get('feature_count', 0)} "
            f"sketches={body.get('sketch_count', 0)}"
            + (f" chain={chain}" if chain else "")
        )
    return lines


def _extent_str(d: dict) -> str:
    bbox = d.get("model_bbox")
    if isinstance(bbox, dict):
        return (
            f"{bbox['x_length']:.2f} x {bbox['y_length']:.2f} x {bbox['z_length']:.2f}"
        )
    return "no geometry"


def _category_str(d: dict) -> str:
    counts = d.get("category_counts") or {}
    if not counts:
        return "-"
    return ", ".join(f"{k}:{v}" for k, v in sorted(counts.items()))


def _render_doc_table(d: dict) -> list[str]:
    lines = [
        f"- '{d.get('name')}': {d.get('object_count', 0)} object(s), "
        f"{d.get('unhealthy_count', 0)} unhealthy, extent {_extent_str(d)}, "
        f"categories [{_category_str(d)}]"
        + (" [truncated]" if d.get("objects_truncated") else "")
    ]

    if d.get("delta") and not d.get("delta_seeded"):
        added = d.get("added_object_names") or []
        modified = d.get("modified_object_names") or []
        removed = d.get("removed_object_names") or []
        by_name = {o.get("name"): o for o in d.get("objects", [])}
        lines.append(
            f"  delta vs last snapshot: {len(added)} added, "
            f"{len(modified)} modified, {len(removed)} removed, "
            f"{d.get('unchanged_count', 0)} unchanged"
        )
        if added:
            lines.append("  ADDED:")
            lines.extend(_object_table([by_name[n] for n in added if n in by_name]))
        if modified:
            lines.append("  MODIFIED:")
            lines.extend(_object_table([by_name[n] for n in modified if n in by_name]))
        if removed:
            lines.append("  REMOVED: " + ", ".join(removed))
        if not (added or modified or removed):
            lines.append("  no changes since last snapshot")
    else:
        if d.get("delta_seeded"):
            lines.append("  delta baseline seeded (full snapshot below)")
        lines.extend(_object_table(d.get("objects", [])))

    bodies = d.get("bodies")
    if bodies:
        lines.extend(_body_lines(bodies))
    return lines


@mcp.tool()
def get_world_state(
    ctx: Context,
    doc_name: str | None = None,
    include_feature_tree: bool = True,
    include_geometry: bool = True,
    max_objects: int = 400,
    no_vp: bool = False,
    delta: bool = False,
    fmt: str = "table",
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
      - category_counts: how many objects per category — Body, Sketch,
        PartDesignFeature, PartFeature, Assembly, Arch (BIM), TechDraw,
        Spreadsheet, Mesh, Draft, Datum, and Other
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

    To keep context small, prefer delta=True on repeat calls (returns only what
    changed since the last snapshot) and fmt="table" (the default compact layout). For
    reading only a few specific fields across many objects, prefer execute_code with a
    filtered query over dumping the whole scene.

    Args:
        doc_name: Limit the digest to a single document. Omit to digest every open document.
        include_feature_tree: Include PartDesign body feature chains. Default True.
        include_geometry: Include per-object volume/area/counts/bbox and the model bbox. Default True.
        max_objects: Cap the number of objects detailed per document (newest beyond the
                     cap are summarized in counts only). Default 400.
        no_vp: When True, skip all viewport/shape introspection (per-object shape health,
               geometry, and feature-node shape summaries) so the digest never touches
               the 3D view or blocks it. Returns lightweight object entries (name, label,
               type_id, category, visibility, state-based issues) plus the feature tree
               structure. Use for cheap, non-blocking scans. Default False.
        delta: When True, return only the objects added, modified, or removed since the
               previous get_world_state call for the same document (with an unchanged
               count), instead of the full object list. The first call for a document,
               or a call with different include_geometry/no_vp options, seeds a full
               baseline and returns the full snapshot. Default False.
        fmt: Output layout for the object list: "table" (compact, token-efficient,
             default) or "json" (full nested JSON payload). Both carry the same fields.
    """
    try:
        res = get_parashell_connection().get_world_state(
            doc_name, include_feature_tree, include_geometry, max_objects, no_vp, delta
        )
        if not res.get("success"):
            return text_response(f"Failed to get world state: {res.get('error')}")

        documents = res.get("documents", []) or []
        if not documents:
            return text_response(
                "No open documents. Create or open a document before inspecting world state."
            )

        active = res.get("active_document")
        header = (
            f"World state: {res.get('document_count', len(documents))} open document(s)."
            + (f" Active: '{active}'." if active else " No active document.")
            + (" [delta: changes since last snapshot]" if delta else "")
        )

        if fmt == "json":
            summary_lines = [header]
            for d in documents:
                summary_lines.append(
                    f"  - '{d.get('name')}': {d.get('object_count', 0)} object(s), "
                    f"{d.get('unhealthy_count', 0)} unhealthy, extent {_extent_str(d)}"
                    + (" [object list truncated]" if d.get("objects_truncated") else "")
                )
            payload = {
                "active_document": active,
                "document_count": res.get("document_count", len(documents)),
                "documents": documents,
            }
            response = [
                TextContent(type="text", text="\n".join(summary_lines)),
                TextContent(
                    type="text",
                    text=json.dumps(
                        payload, ensure_ascii=False, separators=(",", ":"), default=str
                    ),
                ),
            ]
        else:
            lines = [header]
            for d in documents:
                lines.extend(_render_doc_table(d))
            response = [TextContent(type="text", text="\n".join(lines))]

        return apply_output_budget(response, "get_world_state")
    except Exception as e:
        logger.error(f"Failed to get world state: {e}")
        return text_response(f"Failed to get world state: {e}")
