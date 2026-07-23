from __future__ import annotations

import hashlib
import json as _json

from rpc import *


_WORLD_STATE_DELTA_CACHE: dict[str, dict[str, Any]] = {}


def _entry_hash(entry: dict[str, Any]) -> str:
    payload = _json.dumps(entry, sort_keys=True, default=str)
    return hashlib.sha1(payload.encode("utf-8"), usedforsecurity=False).hexdigest()


def _apply_delta(doc_report: dict[str, Any], signature: str) -> None:
    name = doc_report["name"]
    entries = doc_report.get("objects", []) or []
    current = {e["name"]: _entry_hash(e) for e in entries}
    entries_by_name = {e["name"]: e for e in entries}

    cached = _WORLD_STATE_DELTA_CACHE.get(name)
    _WORLD_STATE_DELTA_CACHE[name] = {"sig": signature, "objects": current}

    if not cached or cached.get("sig") != signature:
        doc_report["delta"] = True
        doc_report["delta_seeded"] = True
        return

    prev = cached.get("objects", {})
    added = [entries_by_name[n] for n in current if n not in prev]
    modified = [
        entries_by_name[n] for n in current if n in prev and current[n] != prev[n]
    ]
    removed = [n for n in prev if n not in current]
    unchanged = sum(1 for n in current if n in prev and current[n] == prev[n])

    doc_report["delta"] = True
    doc_report["delta_seeded"] = False
    doc_report["objects"] = added + modified
    doc_report["added_object_names"] = [e["name"] for e in added]
    doc_report["modified_object_names"] = [e["name"] for e in modified]
    doc_report["removed_object_names"] = removed
    doc_report["unchanged_count"] = unchanged


@rpc_method
def get_world_state(
    self,
    doc_name: str | None = None,
    include_feature_tree: bool = True,
    include_geometry: bool = True,
    max_objects: int = 400,
    no_vp: bool = False,
    delta: bool = False,
) -> dict[str, Any]:
    use_geometry = include_geometry and not no_vp
    signature = f"geom={use_geometry};no_vp={bool(no_vp)}"

    def task():
        try:
            if doc_name:
                doc = FreeCAD.getDocument(doc_name)
                if not doc:
                    return f"Document '{doc_name}' not found"
                docs = [doc]
            else:
                docs = list(FreeCAD.listDocuments().values())

            active = FreeCAD.ActiveDocument
            active_name = active.Name if active is not None else None

            documents: list[dict[str, Any]] = []
            for d in docs:
                all_objects = list(d.Objects)
                if max_objects > 0:
                    returned_objects = all_objects[:max_objects]
                else:
                    returned_objects = all_objects
                truncated = len(returned_objects) < len(all_objects)

                object_entries: list[dict[str, Any]] = []
                unhealthy = 0
                category_counts: dict[str, int] = {}
                union_bbox: dict[str, float] | None = None

                for index, obj in enumerate(all_objects):
                    type_id = str(getattr(obj, "TypeId", ""))
                    category = _feature_category(type_id)
                    category_counts[category] = category_counts.get(category, 0) + 1
                    if no_vp:
                        health = None
                        issues = _object_issues_light(obj)
                    else:
                        health = _object_health(obj)
                        issues = health.get("issues", []) or []
                    if issues:
                        unhealthy += 1

                    shape_info = None
                    bbox = None
                    if use_geometry and health is not None:
                        candidate = health.get("shape")
                        if isinstance(candidate, dict):
                            shape_info = candidate
                            bbox = shape_info.get("bbox")
                            if (
                                isinstance(bbox, dict)
                                and category != "Datum"
                                and _is_finite_model_bbox(bbox)
                            ):
                                union_bbox = _merge_bbox(union_bbox, bbox)

                    if index >= len(returned_objects):
                        continue

                    entry: dict[str, Any] = {
                        "name": obj.Name,
                        "label": getattr(obj, "Label", obj.Name),
                        "type_id": type_id,
                        "category": category,
                        "visible": bool(getattr(obj, "Visibility", False)),
                        "issues": issues,
                    }

                    placement = getattr(obj, "Placement", None)
                    if isinstance(placement, FreeCAD.Placement):
                        pos = placement.Base
                        axis = placement.Rotation.Axis
                        entry["placement"] = {
                            "position": [
                                float(pos.x),
                                float(pos.y),
                                float(pos.z),
                            ],
                            "rotation_axis": [
                                float(axis.x),
                                float(axis.y),
                                float(axis.z),
                            ],
                            "rotation_deg": float(placement.Rotation.Angle)
                            * 180.0
                            / math.pi,
                        }

                    if shape_info is not None:
                        entry["geometry"] = {
                            "volume": shape_info.get("volume"),
                            "area": shape_info.get("area"),
                            "solid_count": shape_info.get("solid_count"),
                            "face_count": shape_info.get("face_count"),
                            "edge_count": shape_info.get("edge_count"),
                            "bbox": bbox,
                        }

                    object_entries.append(entry)

                doc_report: dict[str, Any] = {
                    "name": d.Name,
                    "label": getattr(d, "Label", d.Name),
                    "file_name": getattr(d, "FileName", "") or None,
                    "is_active": d.Name == active_name,
                    "modified": bool(getattr(d, "Modified", False)),
                    "object_count": len(all_objects),
                    "returned_object_count": len(object_entries),
                    "objects_truncated": truncated,
                    "unhealthy_count": unhealthy,
                    "category_counts": category_counts,
                    "model_bbox": union_bbox,
                    "objects": object_entries,
                }

                if include_feature_tree:
                    tracked: set[str] = set()
                    bodies = [
                        o
                        for o in d.Objects
                        if str(getattr(o, "TypeId", "")).startswith("PartDesign::Body")
                    ]
                    doc_report["bodies"] = [
                        _serialize_partdesign_body(b, tracked, no_vp) for b in bodies
                    ]

                if delta:
                    _apply_delta(doc_report, signature)

                documents.append(doc_report)

            return {
                "active_document": active_name,
                "document_count": len(documents),
                "documents": documents,
            }
        except Exception as e:
            return f"get_world_state error: {e}"

    rpc_request_queue.put(task)
    res = rpc_response_queue.get(timeout=self.TIMEOUT)
    if isinstance(res, dict):
        return {"success": True, **res}
    return {"success": False, "error": str(res)}
