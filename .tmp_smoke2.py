import sys, types, time, queue, importlib.util, os

fc = types.ModuleType("FreeCAD")
fc.Console = types.SimpleNamespace(PrintMessage=lambda *_: None, PrintError=lambda *_: None, PrintWarning=lambda *_: None)
fc.getUserAppDataDir = lambda: "/tmp"
class _Vec:
    def __init__(self,x=0,y=0,z=0): self.x,self.y,self.z=x,y,z
fc.Vector=_Vec; fc.Rotation=lambda *a,**k:None; fc.Placement=lambda *a,**k:None
fc.Document=type("Document",(),{})
sys.modules["FreeCAD"]=fc
fcg=types.ModuleType("FreeCADGui"); fcg.getMainWindow=lambda:None; fcg.updateGui=lambda:None
sys.modules["FreeCADGui"]=fcg
disc=types.ModuleType("discovery"); disc.publish=lambda **k:None; disc.clear=lambda:None
sys.modules["discovery"]=disc
tel=types.ModuleType("parashell_telemetry"); tel.capture_exception=lambda *a,**k:None
sys.modules["parashell_telemetry"]=tel

# Fake QtCore whose singleShot defers into a manual event queue we pump.
EVENTS=[]
class _QTimer:
    @staticmethod
    def singleShot(ms, cb): EVENTS.append(cb)
qtcore=types.SimpleNamespace(QTimer=_QTimer)

BRIDGE=os.path.join("modules","src","bridge")
sys.path.insert(0,BRIDGE)
spec=importlib.util.spec_from_file_location("rpc",os.path.join(BRIDGE,"rpc.py"))
rpc=importlib.util.module_from_spec(spec); sys.modules["rpc"]=rpc; spec.loader.exec_module(rpc)
rpc.set_qtcore(qtcore)  # make _resolve_qtcore return our fake

class FakeObj:
    def __init__(self,name,type_id="App::Feature",delay=0.0,touched=True):
        self.Name=name;self.Label=name;self.TypeId=type_id
        self.State=["Touched"] if touched else [];self._delay=delay
    def mustExecute(self): return "Touched" in self.State
class FakeDoc:
    def __init__(self,name,objs):
        self.Name=name;self.Objects=objs;self.TopologicalSortedObjects=objs;self.recomputed=[]
    def clearRedos(self):pass
    def recomputeFeature(self,obj):
        if obj._delay: time.sleep(obj._delay)
        self.recomputed.append(obj.Name); obj.State=[]
_DOCS={}
fc.getDocument=lambda n:_DOCS.get(n); fc.listDocuments=lambda:_DOCS

# Async handoff: verify running report has correct top-level objects_recomputed,
# and that resume yields via singleShot (EVENTS), one slice per pump.
objs=[FakeObj(f"O{i}",delay=0.05) for i in range(10)]
doc=FakeDoc("Big",objs); _DOCS.clear(); _DOCS["Big"]=doc
job=rpc._new_recompute_job("Big",force=True,clear_redo=False,soft_timeout=60.0)
slot=queue.Queue()
rpc._run_recompute_slice(job,slot,async_threshold=0.15)
res=slot.get_nowait()
assert res["status"]=="running", res
assert res["objects_recomputed"]>0, res
top_recomputed=res["objects_recomputed"]
print("running report objects_recomputed =", top_recomputed, "(non-zero, top-level)")

# Exactly one resume was scheduled via singleShot (not run inline).
assert len(EVENTS)==1, EVENTS
pumps=0
while EVENTS:
    cb=EVENTS.pop(0); pumps+=1; cb()
    if pumps>1000: raise SystemExit("did not terminate")
snap=rpc._recompute_job_snapshot(job["job_id"])
assert snap["status"]=="complete", snap
assert snap["objects_recomputed"]==10, snap
# Each slice yields: with 0.05s*10=0.5s work and 0.4s budget, expect >1 pump.
print("resumed via singleShot in", pumps, "yielding slices ->", snap["status"], snap["objects_recomputed"])
assert pumps>=2, f"slices should yield across multiple event-loop turns, got {pumps}"

print("\nSMOKE2 PASSED")
