from __future__ import annotations

import ast

from parashell_test_support import BRIDGE_DIR


def _load_recompute_one():
    """Extract the real ``_recompute_one`` from rpc.py without importing FreeCAD.

    ``rpc.py`` imports FreeCAD, PySide, and the whole rpc_methods package at
    module load time, none of which exist in the test environment. The
    function under test only uses the ``doc``/``obj`` arguments and the
    ``Exception`` builtin, so we compile just that definition and run it against
    fakes that mimic a PartDesign Body/Sketch/Pad chain.
    """
    source = (BRIDGE_DIR / "rpc.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    func = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "_recompute_one"
    )
    module = ast.Module(body=[func], type_ignores=[])
    ast.fix_missing_locations(module)
    namespace: dict[str, object] = {}
    exec(compile(module, filename=str(BRIDGE_DIR / "rpc.py"), mode="exec"), namespace)
    return namespace["_recompute_one"]


class _FakeObject:
    def __init__(self, name: str, type_id: str, touched: bool = True) -> None:
        self.Name = name
        self.Label = name
        self.TypeId = type_id
        self.State = ["Touched"] if touched else []
        self.recompute_calls: list[bool] = []

    def mustExecute(self) -> bool:
        return "Touched" in self.State

    def recompute(self, recursive: bool = False) -> bool:
        self.recompute_calls.append(recursive)
        return True


class _FakeDocument:
    """Mimics the App.Document binding that lacks ``recomputeFeature``."""

    def __init__(self, objects: list[_FakeObject]) -> None:
        self.Objects = objects
        self.recompute_args: list[tuple[list[_FakeObject], bool, bool]] = []

    def recompute(self, objs=None, force=False, check_cycle=False):
        self.recompute_args.append((list(objs) if objs else objs, force, check_cycle))
        return len(objs) if objs else len(self.Objects)


def _part_design_document() -> tuple[_FakeDocument, list[_FakeObject]]:
    body = _FakeObject("Body", "PartDesign::Body")
    sketch = _FakeObject("Sketch", "Sketcher::SketchObject")
    pad = _FakeObject("Pad", "PartDesign::Pad")
    objects = [body, sketch, pad]
    return _FakeDocument(objects), objects


def test_recompute_one_uses_document_recompute_not_recomputefeature() -> None:
    recompute_one = _load_recompute_one()
    doc, objects = _part_design_document()

    # The old implementation called doc.recomputeFeature(obj), which raised
    # AttributeError on this App.Document binding. Expose it here and assert it
    # is never touched so the regression can never silently return.
    def _forbidden(_obj):  # noqa: ANN001
        raise AssertionError("recomputeFeature must not be called")

    doc.recomputeFeature = _forbidden  # type: ignore[attr-defined]

    outcome, error = recompute_one(doc, objects[0], force=True)
    assert outcome == "recomputed"
    assert error is None
    assert doc.recompute_args == [([objects[0]], True, False)]


def test_force_recompute_covers_every_partdesign_object() -> None:
    recompute_one = _load_recompute_one()
    doc, objects = _part_design_document()

    for obj in objects:
        outcome, error = recompute_one(doc, obj, force=True)
        assert outcome == "recomputed"
        assert error is None

    assert doc.recompute_args == [
        ([objects[0]], True, False),
        ([objects[1]], True, False),
        ([objects[2]], True, False),
    ]


def test_recompute_one_falls_back_to_object_recompute() -> None:
    recompute_one = _load_recompute_one()
    doc, objects = _part_design_document()
    pad = objects[2]

    def _raise(*_args, **_kwargs):
        raise TypeError("bound method signature mismatch")

    doc.recompute = _raise  # type: ignore[assignment]

    outcome, error = recompute_one(doc, pad, force=True)
    assert outcome == "recomputed"
    assert error is None
    assert pad.recompute_calls == [False]


def test_rpc_source_never_references_recomputefeature() -> None:
    source = (BRIDGE_DIR / "rpc.py").read_text(encoding="utf-8")
    assert "recomputeFeature" not in source
