from __future__ import annotations

from rpc import *


@rpc_method
def get_objects(self, doc_name):
    def task():
        doc = FreeCAD.getDocument(doc_name)
        if doc:
            return [
                serialize_object(obj, include_sketch_detail=False)
                for obj in doc.Objects
            ]
        return []

    return _run_gui_read(task, timeout=self.TIMEOUT)
