"""Regression tests for PartDesign Body membership via edit_object.

These cover the manual edit path: setting ``Group``/``Tip`` on a
``PartDesign::Body`` through ``_set_object_property`` must route through
``body.addObject`` so features gain the linkage needed to compute a solid,
and must surface ``addObject`` failures instead of masking them.
"""

import importlib.util
import sys
import types
from pathlib import Path

import pytest

_BRIDGE_DIR = Path(__file__).resolve().parent.parent / "modules" / "src" / "bridge"


def _install_freecad_stub() -> None:
    if "FreeCAD" in sys.modules:
        return

    class _Vector:
        def __init__(self, x=0.0, y=0.0, z=0.0):
            self.x, self.y, self.z = x, y, z

    class _Rotation:
        def __init__(self, *args, **kwargs):
            self.Axis = _Vector(0, 0, 1)
            self.Angle = 0.0

    class _Placement:
        def __init__(self, *args, **kwargs):
            self.Base = _Vector()
            self.Rotation = _Rotation()

    class _Document:
        pass

    class _Console:
        @staticmethod
        def PrintMessage(*_a, **_k):
            pass

        PrintWarning = PrintMessage
        PrintError = PrintMessage

    freecad = types.ModuleType("FreeCAD")
    freecad.Vector = _Vector
    freecad.Rotation = _Rotation
    freecad.Placement = _Placement
    freecad.Document = _Document
    freecad.Console = _Console
    freecad.GuiUp = False
    sys.modules["FreeCAD"] = freecad
    sys.modules["FreeCADGui"] = types.ModuleType("FreeCADGui")
    sys.modules["discovery"] = types.ModuleType("discovery")
    telemetry = types.ModuleType("parashell_telemetry")
    telemetry.capture_exception = lambda *_a, **_k: None
    sys.modules["parashell_telemetry"] = telemetry


@pytest.fixture(scope="module")
def rpc():
    _install_freecad_stub()
    if str(_BRIDGE_DIR) not in sys.path:
        sys.path.insert(0, str(_BRIDGE_DIR))
    spec = importlib.util.spec_from_file_location(
        "parashell_rpc_under_test", _BRIDGE_DIR / "rpc.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _FakeObject:
    def __init__(self, name, type_id):
        self.Name = name
        self.Label = name
        self.TypeId = type_id


class _FakeBody:
    def __init__(self, name="Body"):
        self.Name = name
        self.Label = name
        self.TypeId = "PartDesign::Body"
        self.Group = []
        self.Tip = None
        self.added = []
        self.PropertiesList = ["Group", "Tip"]

    def addObject(self, feature):
        self.added.append(feature)
        self.Group.append(feature)
        return feature


class _FakeDoc:
    def __init__(self):
        self.objects = {}

    def register(self, obj):
        self.objects[obj.Name] = obj

    def getObject(self, name):
        return self.objects.get(name)


def test_is_partdesign_body(rpc) -> None:
    assert rpc._is_partdesign_body(_FakeBody()) is True
    assert rpc._is_partdesign_body(_FakeObject("S", "Sketcher::SketchObject")) is False


def test_set_group_on_body_routes_through_add_object(rpc) -> None:
    doc = _FakeDoc()
    body = _FakeBody()
    sketch = _FakeObject("CubeSketch", "Sketcher::SketchObject")
    pad = _FakeObject("CubePad", "PartDesign::Pad")
    for obj in (body, sketch, pad):
        doc.register(obj)

    rpc._set_object_property(doc, body, {"Group": ["CubeSketch", "CubePad"]})

    assert body.added == [sketch, pad]
    assert body.Group == [sketch, pad]


def test_set_tip_on_body_attaches_and_sets_tip(rpc) -> None:
    doc = _FakeDoc()
    body = _FakeBody()
    pad = _FakeObject("CubePad", "PartDesign::Pad")
    doc.register(body)
    doc.register(pad)

    rpc._set_object_property(doc, body, {"Tip": "CubePad"})

    assert pad in body.added
    assert body.Tip is pad


def test_assign_body_group_is_idempotent(rpc) -> None:
    doc = _FakeDoc()
    body = _FakeBody()
    sketch = _FakeObject("CubeSketch", "Sketcher::SketchObject")
    doc.register(body)
    doc.register(sketch)

    rpc._assign_body_group(doc, body, ["CubeSketch"])
    rpc._assign_body_group(doc, body, ["CubeSketch"])

    assert body.added == [sketch]


def test_assign_body_group_propagates_add_object_failure(rpc) -> None:
    class _RejectingBody(_FakeBody):
        def addObject(self, feature):
            raise RuntimeError("feature not allowed in this body")

    doc = _FakeDoc()
    body = _RejectingBody()
    sketch = _FakeObject("CubeSketch", "Sketcher::SketchObject")
    doc.register(body)
    doc.register(sketch)

    with pytest.raises(RuntimeError):
        rpc._assign_body_group(doc, body, ["CubeSketch"])

    assert body.Group == []


def test_assign_body_group_requires_add_object(rpc) -> None:
    class _NoAddObjectBody:
        Name = "LegacyBody"
        TypeId = "PartDesign::Body"
        Group: list = []

    doc = _FakeDoc()
    body = _NoAddObjectBody()
    sketch = _FakeObject("CubeSketch", "Sketcher::SketchObject")
    doc.register(sketch)

    with pytest.raises(ValueError):
        rpc._assign_body_group(doc, body, ["CubeSketch"])
