from __future__ import annotations

from rpc import *


@rpc_method
def make_padded_rectangle(
    self,
    doc_name: str,
    params: dict[str, Any],
    recompute: bool = True,
) -> dict[str, Any]:
    def task():
        try:
            import Part
            import Sketcher

            doc = FreeCAD.getDocument(doc_name)
            if not doc:
                return f"Document '{doc_name}' not found"

            length = float(params.get("length"))
            width = float(params.get("width"))
            height = float(params.get("height"))
            if length <= 0 or width <= 0 or height <= 0:
                raise ValueError("length, width, and height must be > 0")

            body_name = params.get("body_name") or "Body"
            sketch_name = params.get("sketch_name") or "Sketch"
            pad_name = params.get("pad_name") or "Pad"

            body = doc.getObject(body_name)
            body_created = False
            if body is None:
                body = doc.addObject("PartDesign::Body", body_name)
                body_created = True
            elif not str(getattr(body, "TypeId", "")).startswith("PartDesign::Body"):
                raise ValueError(
                    f"Object '{body_name}' exists but is not a PartDesign::Body "
                    f"(TypeId={getattr(body, 'TypeId', 'unknown')})"
                )

            # The Body's Origin (and its origin planes) is created lazily; a
            # recompute realises Origin.OriginFeatures so the sketch can attach
            # to the XY plane by role rather than a fragile object name.
            if body_created:
                doc.recompute()

            xy_plane = _body_origin_plane(body, "XY_Plane")

            sketch = body.newObject("Sketcher::SketchObject", sketch_name)
            if xy_plane is not None:
                _attach_sketch(sketch, xy_plane)

            # Corner-at-origin rectangle: v0=(0,0) v1=(L,0) v2=(L,W) v3=(0,W).
            v0 = FreeCAD.Vector(0.0, 0.0, 0.0)
            v1 = FreeCAD.Vector(length, 0.0, 0.0)
            v2 = FreeCAD.Vector(length, width, 0.0)
            v3 = FreeCAD.Vector(0.0, width, 0.0)
            bottom = sketch.addGeometry(Part.LineSegment(v0, v1), False)
            right = sketch.addGeometry(Part.LineSegment(v1, v2), False)
            top = sketch.addGeometry(Part.LineSegment(v2, v3), False)
            left = sketch.addGeometry(Part.LineSegment(v3, v0), False)

            # Join the four corners (pos 1=start, 2=end).
            sketch.addConstraint(Sketcher.Constraint("Coincident", bottom, 2, right, 1))
            sketch.addConstraint(Sketcher.Constraint("Coincident", right, 2, top, 1))
            sketch.addConstraint(Sketcher.Constraint("Coincident", top, 2, left, 1))
            sketch.addConstraint(Sketcher.Constraint("Coincident", left, 2, bottom, 1))

            # Make it a true rectangle.
            sketch.addConstraint(Sketcher.Constraint("Horizontal", bottom))
            sketch.addConstraint(Sketcher.Constraint("Horizontal", top))
            sketch.addConstraint(Sketcher.Constraint("Vertical", left))
            sketch.addConstraint(Sketcher.Constraint("Vertical", right))

            # Lock the bottom-left corner to the sketch origin (RootPoint is
            # geometry index -1, pos 1) to remove the remaining translation DoF.
            sketch.addConstraint(Sketcher.Constraint("Coincident", bottom, 1, -1, 1))

            # Dimension the rectangle (removes the final 2 DoF).
            sketch.addConstraint(
                Sketcher.Constraint("DistanceX", bottom, 1, bottom, 2, length)
            )
            sketch.addConstraint(
                Sketcher.Constraint("DistanceY", right, 1, right, 2, width)
            )

            doc.recompute()

            pad = body.newObject("PartDesign::Pad", pad_name)
            pad.Profile = sketch
            pad.Length = height
            body.Tip = pad
            try:
                sketch.Visibility = False
            except Exception:
                pass

            placement = _placement_from_dict(params.get("placement"))
            if placement is not None:
                body.Placement = placement.multiply(body.Placement)

            if recompute:
                doc.recompute()

            shape = getattr(pad, "Shape", None)
            volume = None
            if shape is not None:
                try:
                    volume = float(shape.Volume)
                except Exception:
                    volume = None

            return {
                "body": body.Name,
                "sketch": sketch.Name,
                "pad": pad.Name,
                "tip": body.Tip.Name if body.Tip is not None else None,
                "length": length,
                "width": width,
                "height": height,
                "is_cube": length == width == height,
                "fully_constrained": bool(getattr(sketch, "FullyConstrained", False)),
                "volume": volume,
            }
        except Exception as e:
            return f"make_padded_rectangle error: {e}"

    rpc_request_queue.put(task)
    res = rpc_response_queue.get(timeout=self.TIMEOUT)
    if isinstance(res, dict):
        return {"success": True, **res}
    return {"success": False, "error": str(res)}


def _body_origin_plane(body, role: str):
    origin = getattr(body, "Origin", None)
    if origin is None:
        return None
    features = list(getattr(origin, "OriginFeatures", []) or [])
    for feature in features:
        if str(getattr(feature, "Role", "")) == role:
            return feature
    return None


def _attach_sketch(sketch, plane) -> None:
    support = [(plane, "")]
    if hasattr(sketch, "AttachmentSupport"):
        sketch.AttachmentSupport = support
    elif hasattr(sketch, "Support"):
        sketch.Support = support
    sketch.MapMode = "FlatFace"
