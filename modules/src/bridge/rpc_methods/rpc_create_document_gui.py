from __future__ import annotations

from rpc import *


@rpc_method
def _create_document_gui(self, name):
    docs = FreeCAD.listDocuments()
    existing = docs.get(name)
    if existing is None:
        for candidate in docs.values():
            if getattr(candidate, "Label", None) == name:
                existing = candidate
                break
    reused = existing is not None
    doc = existing if reused else FreeCAD.newDocument(name)
    doc.recompute()
    try:
        FreeCAD.setActiveDocument(doc.Name)
    except Exception:
        pass
    verb = "reused" if reused else "created"
    FreeCAD.Console.PrintMessage(f"Document '{doc.Name}' {verb} via RPC.\n")
    return {"name": doc.Name, "label": doc.Label, "reused": reused}
