from __future__ import annotations

import importlib
import json
import os
import sys
import types

import pytest


class _FakeObject:
    def __init__(self, name, type_id, label=None, properties=None):
        self.Name = name
        self.TypeId = type_id
        self.Label = label or name
        self._prop_names: list[str] = []
        for key, value in (properties or {}).items():
            setattr(self, key, value)
            self._prop_names.append(key)

    @property
    def PropertiesList(self):
        return ["Label", "TypeId"] + list(self._prop_names)

    def set_property(self, key, value):
        setattr(self, key, value)
        if key not in self._prop_names and key not in ("Label", "TypeId"):
            self._prop_names.append(key)

    def snapshot(self):
        return {
            "Name": self.Name,
            "TypeId": self.TypeId,
            "Label": self.Label,
            "props": {name: getattr(self, name) for name in self._prop_names},
        }

    @classmethod
    def from_snapshot(cls, data):
        return cls(data["Name"], data["TypeId"], data["Label"], data["props"])


class _FakeDoc:
    def __init__(self, name, file_name=""):
        self.Name = name
        self.FileName = file_name
        self.Objects: list[_FakeObject] = []
        self.UndoMode = 0
        self.transaction_stack: list[str] = []
        self.committed: list[str] = []
        self.aborted = 0
        self.recomputes = 0

    def getObject(self, name):
        for obj in self.Objects:
            if obj.Name == name:
                return obj
        return None

    def add(self, obj: _FakeObject):
        self.Objects.append(obj)
        return obj

    def removeObject(self, name):
        self.Objects = [obj for obj in self.Objects if obj.Name != name]

    def openTransaction(self, tid):
        self.transaction_stack.append(tid)

    def commitTransaction(self):
        if self.transaction_stack:
            self.committed.append(self.transaction_stack.pop())

    def abortTransaction(self):
        self.aborted += 1
        if self.transaction_stack:
            self.transaction_stack.pop()

    def recompute(self):
        self.recomputes += 1
        return 0

    def save(self):
        if not self.FileName:
            raise ValueError("document has no file name")
        self._write(self.FileName)
        return True

    def saveAs(self, path):
        self.FileName = path
        self._write(path)

    def saveCopy(self, path):
        self._write(path)

    def _write(self, path):
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(
                {"name": self.Name, "objects": [o.snapshot() for o in self.Objects]},
                handle,
            )


class _FakeFreeCADRegistry:
    def __init__(self):
        self.docs: dict[str, _FakeDoc] = {}
        self.opened_paths: list[str] = []

    def add(self, doc: _FakeDoc):
        self.docs[doc.Name] = doc
        return doc

    def getDocument(self, name):
        if name in self.docs:
            return self.docs[name]
        raise NameError(f"Unknown document '{name}'")

    def closeDocument(self, name):
        self.docs.pop(name, None)

    def openDocument(self, path):
        base = os.path.splitext(os.path.basename(path))[0]
        with open(path, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
        doc = _FakeDoc(base, file_name="")
        doc.Objects = [_FakeObject.from_snapshot(item) for item in payload["objects"]]
        self.docs[base] = doc
        self.opened_paths.append(path)
        return doc


class _SyncResponse:
    def __init__(self):
        self.value = None

    def get(self, timeout=None):
        return self.value


class _SyncQueue:
    def __init__(self, response: _SyncResponse):
        self.response = response

    def put(self, task):
        self.response.value = task()

    def empty(self):
        return True


class _TxnHarness:
    def __init__(self, rpc, registry, response):
        self.rpc = rpc
        self.registry = registry
        self._response = response

        class _Server:
            TIMEOUT = 5

        self.server = _Server()

    def _run(self, module_name, func_name, *args):
        module = importlib.import_module(module_name)
        module.rpc_request_queue = self.rpc.rpc_request_queue
        module.rpc_response_queue = self.rpc.rpc_response_queue
        return getattr(module, func_name)(self.server, *args)

    def create(self, doc_name, label=None, reason=None):
        return self._run(
            "rpc_transaction_create", "transaction_create", doc_name, label, reason
        )

    def plan(self, tid):
        return self._run("rpc_transaction_plan", "transaction_plan", tid)

    def apply(self, tid):
        return self._run("rpc_transaction_apply", "transaction_apply", tid)

    def cancel(self, tid):
        return self._run("rpc_transaction_cancel", "transaction_cancel", tid)

    def get(self, tid):
        return self._run("rpc_transaction_get", "transaction_get", tid)

    def delete(self, tid):
        return self._run("rpc_transaction_delete", "transaction_delete", tid)

    def listing(self, doc_name=None):
        return self._run("rpc_transaction_list", "transaction_list", doc_name)

    def rollback(self, tid):
        return self._run(
            "rpc_rollback_to_transaction", "rollback_to_transaction", tid
        )


@pytest.fixture()
def txn(monkeypatch, tmp_path):
    for name in list(sys.modules):
        if name == "rpc" or name.startswith("rpc_"):
            sys.modules.pop(name, None)

    registry = _FakeFreeCADRegistry()
    freecad = sys.modules["FreeCAD"]

    class _Vector:
        def __init__(self, *args):
            self.args = args

    monkeypatch.setattr(freecad, "Vector", _Vector, raising=False)
    monkeypatch.setattr(freecad, "Placement", type("Placement", (), {}), raising=False)
    monkeypatch.setattr(freecad, "Rotation", type("Rotation", (), {}), raising=False)
    monkeypatch.setattr(freecad, "getDocument", registry.getDocument, raising=False)
    monkeypatch.setattr(freecad, "closeDocument", registry.closeDocument, raising=False)
    monkeypatch.setattr(freecad, "openDocument", registry.openDocument, raising=False)
    monkeypatch.setattr(
        freecad,
        "Console",
        types.SimpleNamespace(
            PrintMessage=lambda *_: None,
            PrintError=lambda *_: None,
            PrintWarning=lambda *_: None,
        ),
        raising=False,
    )

    rpc = importlib.import_module("rpc")
    response = _SyncResponse()
    monkeypatch.setattr(rpc, "rpc_request_queue", _SyncQueue(response))
    monkeypatch.setattr(rpc, "rpc_response_queue", response)
    monkeypatch.setattr(rpc, "_engage_viewport_lock", lambda *a, **k: None)
    monkeypatch.setattr(rpc, "_release_viewport_lock", lambda *a, **k: None)
    monkeypatch.setattr(rpc, "_default_autosave_dir", lambda: str(tmp_path))
    rpc._transactions.clear()
    rpc._active_txn_by_doc.clear()

    return _TxnHarness(rpc, registry, response)


def _build_baseline_document(registry, tmp_path):
    doc = _FakeDoc("Complex_Assembly", file_name=str(tmp_path / "Complex_Assembly.FCStd"))
    doc.add(
        _FakeObject(
            "Sketch",
            "Sketcher::SketchObject",
            "MainSketch",
            {"ConstraintCount": 6, "GeometryCount": 5, "FullyConstrained": True},
        )
    )
    doc.add(_FakeObject("RefPoint", "Part::Vertex", "ReferencePoint", {"X": 0.0}))
    doc.add(_FakeObject("BaseBox", "Part::Box", "BaseBox", {"Length": 10.0}))
    registry.add(doc)
    return doc


def _apply_baseline_checkpoint(txn):
    created = txn.create("Complex_Assembly", label="Baseline")
    assert created["success"], created
    tid = created["transaction"]["id"]
    applied = txn.apply(tid)
    assert applied["success"], applied
    assert applied["transaction"]["status"] == "applied"
    return tid


def _stage_complex_edits(doc):
    doc.removeObject("RefPoint")
    sketch = doc.getObject("Sketch")
    sketch.set_property("ConstraintCount", 5)
    sketch.set_property("FullyConstrained", False)
    for index in range(1, 6):
        doc.add(
            _FakeObject(
                f"Feature{index}",
                "PartDesign::Pad",
                f"Feature{index}",
                {"Length": float(index), "Reversed": False},
            )
        )


def test_complex_transaction_preview_then_rollback_leaves_document_intact(
    txn, tmp_path
):
    doc = _build_baseline_document(txn.registry, tmp_path)
    baseline_names = sorted(o.Name for o in doc.Objects)
    baseline_sketch_constraints = doc.getObject("Sketch").ConstraintCount

    baseline_tid = _apply_baseline_checkpoint(txn)

    complex_created = txn.create("Complex_Assembly", label="Delete constraint + build")
    assert complex_created["success"], complex_created
    complex_tid = complex_created["transaction"]["id"]

    live = txn.registry.getDocument("Complex_Assembly")
    _stage_complex_edits(live)

    preview = txn.plan(complex_tid)
    assert preview["success"], preview
    assert preview["actionable"] is True
    assert preview["transaction_status"] == "open"
    plan = preview["plan"]
    assert sorted(item["name"] for item in plan["add"]) == [
        "Feature1",
        "Feature2",
        "Feature3",
        "Feature4",
        "Feature5",
    ]
    assert [item["name"] for item in plan["destroy"]] == ["RefPoint"]
    assert [item["name"] for item in plan["change"]] == ["Sketch"]

    applied = txn.apply(complex_tid)
    assert applied["success"], applied
    assert applied["transaction"]["status"] == "applied"
    assert applied["checkpoint"] is True
    post_apply = txn.registry.getDocument("Complex_Assembly")
    assert post_apply.getObject("RefPoint") is None
    assert post_apply.getObject("Feature5") is not None
    assert post_apply.getObject("Sketch").ConstraintCount == 5

    rolled = txn.rollback(baseline_tid)
    assert rolled["success"], rolled
    assert rolled["document"] == "Complex_Assembly"
    assert rolled["document_identity_preserved"] is True
    assert complex_tid in rolled["superseded"]

    restored = txn.registry.getDocument("Complex_Assembly")
    assert restored.Name == "Complex_Assembly"
    assert sorted(o.Name for o in restored.Objects) == baseline_names
    assert restored.getObject("RefPoint") is not None
    assert restored.getObject("Sketch").ConstraintCount == baseline_sketch_constraints
    assert restored.getObject("Sketch").FullyConstrained is True
    for index in range(1, 6):
        assert restored.getObject(f"Feature{index}") is None


def test_complex_transaction_history_stays_under_single_identity_after_rollback(
    txn, tmp_path
):
    _build_baseline_document(txn.registry, tmp_path)
    baseline_tid = _apply_baseline_checkpoint(txn)

    complex_created = txn.create("Complex_Assembly")
    complex_tid = complex_created["transaction"]["id"]
    _stage_complex_edits(txn.registry.getDocument("Complex_Assembly"))
    txn.apply(complex_tid)
    txn.rollback(baseline_tid)

    listing = txn.listing("Complex_Assembly")
    assert listing["success"], listing
    ids = {record["id"] for record in listing["transactions"]}
    assert {baseline_tid, complex_tid} <= ids
    assert txn.listing()["transactions"]

    baseline_record = txn.get(baseline_tid)
    complex_record = txn.get(complex_tid)
    assert baseline_record["transaction"]["status"] == "applied"
    assert complex_record["transaction"]["status"] == "cancelled"


def test_superseded_transaction_plan_is_historical_and_non_actionable(txn, tmp_path):
    _build_baseline_document(txn.registry, tmp_path)
    baseline_tid = _apply_baseline_checkpoint(txn)
    complex_created = txn.create("Complex_Assembly")
    complex_tid = complex_created["transaction"]["id"]
    _stage_complex_edits(txn.registry.getDocument("Complex_Assembly"))
    txn.apply(complex_tid)
    txn.rollback(baseline_tid)

    plan = txn.plan(complex_tid)
    assert plan["success"] is True
    assert plan["actionable"] is False
    assert plan["transaction_status"] == "cancelled"


def test_cancel_open_complex_transaction_reverts_and_frees_document(txn, tmp_path):
    _build_baseline_document(txn.registry, tmp_path)
    complex_created = txn.create("Complex_Assembly")
    complex_tid = complex_created["transaction"]["id"]
    live = txn.registry.getDocument("Complex_Assembly")
    _stage_complex_edits(live)

    cancelled = txn.cancel(complex_tid)
    assert cancelled["success"], cancelled
    assert cancelled["transaction"]["status"] == "cancelled"
    assert live.aborted == 1

    reopened = txn.create("Complex_Assembly")
    assert reopened["success"], reopened
    assert reopened["status"] == "ok"


def test_applied_complex_transaction_is_immutable_terminal_record(txn, tmp_path):
    _build_baseline_document(txn.registry, tmp_path)
    baseline_tid = _apply_baseline_checkpoint(txn)
    complex_created = txn.create("Complex_Assembly")
    complex_tid = complex_created["transaction"]["id"]
    _stage_complex_edits(txn.registry.getDocument("Complex_Assembly"))
    txn.apply(complex_tid)

    cancel = txn.cancel(complex_tid)
    assert cancel["success"] is False
    assert cancel["status"] == "invalid_state"

    delete = txn.delete(complex_tid)
    assert delete["success"] is False
    assert delete["status"] == "invalid_state"

    reapply = txn.apply(complex_tid)
    assert reapply["success"] is True
    assert reapply["idempotent"] is True

    record = txn.get(complex_tid)["transaction"]
    assert record["status"] == "applied"
    assert record["applied_at"] is not None
    assert record["cancelled_at"] is None
    assert baseline_tid != complex_tid


def test_contention_blocks_second_open_transaction_on_same_document(txn, tmp_path):
    _build_baseline_document(txn.registry, tmp_path)
    first = txn.create("Complex_Assembly")
    assert first["success"], first
    second = txn.create("Complex_Assembly")
    assert second["success"] is False
    assert second["status"] == "contention"


def test_rollback_requires_applied_checkpoint(txn, tmp_path):
    _build_baseline_document(txn.registry, tmp_path)
    created = txn.create("Complex_Assembly")
    open_tid = created["transaction"]["id"]

    result = txn.rollback(open_tid)
    assert result["success"] is False
    assert result["status"] in {"invalid_state", "no_checkpoint"}

    missing = txn.rollback("not-a-real-transaction")
    assert missing["success"] is False
    assert missing["status"] == "not_found"
