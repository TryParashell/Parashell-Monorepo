from __future__ import annotations

import sys
import types

import pytest

from parashell_test_support import BRIDGE_DIR, load_module_from_path


class _RecordingConstraint:
    """Stand-in for ``Sketcher.Constraint`` that records positional args."""

    def __init__(self, *args):
        self.args = args
        self.Name = ""


@pytest.fixture()
def rpc_module(monkeypatch: pytest.MonkeyPatch):
    freecad = types.ModuleType("FreeCAD")
    freecad.Console = types.SimpleNamespace(
        PrintMessage=lambda *_: None,
        PrintError=lambda *_: None,
        PrintWarning=lambda *_: None,
    )
    freecad.getUserAppDataDir = lambda: "/tmp"

    class _Vector:
        def __init__(self, x=0, y=0, z=0):
            self.x, self.y, self.z = x, y, z

    freecad.Vector = _Vector
    freecad.Rotation = lambda *a, **k: None
    freecad.Placement = lambda *a, **k: None
    freecad.Document = type("Document", (), {})
    monkeypatch.setitem(sys.modules, "FreeCAD", freecad)

    gui = types.ModuleType("FreeCADGui")
    gui.getMainWindow = lambda: None
    gui.updateGui = lambda: None
    monkeypatch.setitem(sys.modules, "FreeCADGui", gui)

    discovery = types.ModuleType("discovery")
    discovery.publish = lambda **k: None
    discovery.clear = lambda: None
    monkeypatch.setitem(sys.modules, "discovery", discovery)

    telemetry = types.ModuleType("parashell_telemetry")
    telemetry.capture_exception = lambda *a, **k: None
    monkeypatch.setitem(sys.modules, "parashell_telemetry", telemetry)

    sketcher = types.ModuleType("Sketcher")
    sketcher.Constraint = _RecordingConstraint
    monkeypatch.setitem(sys.modules, "Sketcher", sketcher)

    monkeypatch.syspath_prepend(str(BRIDGE_DIR))
    return load_module_from_path(
        "rpc_constraint_refs_under_test", BRIDGE_DIR / "rpc.py"
    )


def test_to_geo_id_passes_through_plain_indices(rpc_module) -> None:
    assert rpc_module._to_geo_id(0) == (0, None)
    assert rpc_module._to_geo_id(5) == (5, None)


def test_to_geo_id_maps_axes(rpc_module) -> None:
    assert rpc_module._to_geo_id(-1) == (-1, None)
    assert rpc_module._to_geo_id(-2) == (-2, None)
    assert rpc_module._to_geo_id("x_axis") == (-1, None)
    assert rpc_module._to_geo_id("y_axis") == (-2, None)


def test_to_geo_id_remaps_documented_minus_three_to_origin(rpc_module) -> None:
    # Historically documented origin shorthand -> real RootPoint reference.
    assert rpc_module._to_geo_id(-3) == (-1, 1)


def test_to_geo_id_origin_alias_forces_start_position(rpc_module) -> None:
    assert rpc_module._to_geo_id("origin") == (-1, 1)


def test_to_geo_id_rejects_unknown_negative_indices(rpc_module) -> None:
    with pytest.raises(ValueError):
        rpc_module._to_geo_id(-4)


def test_to_geo_id_rejects_unknown_names(rpc_module) -> None:
    with pytest.raises(ValueError):
        rpc_module._to_geo_id("nonsense")


def test_coincident_to_origin_via_minus_three(rpc_module) -> None:
    c = rpc_module._build_sketch_constraint(
        {"type": "Coincident", "first": 0, "first_pos": "start", "second": -3}
    )
    # first geom/pos untouched; origin forced to (-1, start=1) despite -3 input.
    assert c.args == ("Coincident", 0, 1, -1, 1)


def test_coincident_to_origin_via_alias(rpc_module) -> None:
    c = rpc_module._build_sketch_constraint(
        {"type": "Coincident", "first": 2, "first_pos": "end", "second": "origin"}
    )
    assert c.args == ("Coincident", 2, 2, -1, 1)


def test_point_on_object_accepts_x_axis(rpc_module) -> None:
    c = rpc_module._build_sketch_constraint(
        {"type": "PointOnObject", "first": 3, "first_pos": "start", "second": "x_axis"}
    )
    assert c.args == ("PointOnObject", 3, 1, -1)


def test_symmetric_about_origin(rpc_module) -> None:
    c = rpc_module._build_sketch_constraint(
        {
            "type": "Symmetric",
            "first": 0,
            "first_pos": "start",
            "second": 0,
            "second_pos": "end",
            "third": -3,
        }
    )
    assert c.args == ("Symmetric", 0, 1, 0, 2, -1, 1)


def test_distancey_from_origin(rpc_module) -> None:
    c = rpc_module._build_sketch_constraint(
        {
            "type": "DistanceY",
            "first": "origin",
            "second": 1,
            "second_pos": "start",
            "value": 10.0,
        }
    )
    assert c.args == ("DistanceY", -1, 1, 1, 1, 10.0)
