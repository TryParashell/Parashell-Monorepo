from __future__ import annotations

from rpc import *


@rpc_method
def get_object(self, doc_name, obj_name):
    def task():
        doc = FreeCAD.getDocument(doc_name)
        if doc:
            obj = _resolve_object_ref(doc, obj_name)
            return serialize_object(obj) if obj else None
        return None

    return _run_gui_read(task, timeout=self.TIMEOUT)
