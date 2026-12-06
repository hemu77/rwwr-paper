"""Observe EDITH's own Core Audio render-session peak. Never record samples or change volume."""
import ctypes as c,sys,time,uuid
from ctypes import wintypes as w
import psutil
p=c.c_void_p; guid=lambda s:(c.c_ubyte*16).from_buffer_copy(uuid.UUID(s).bytes_le)
def call(obj,n,*types):
    return c.WINFUNCTYPE(c.c_long,p,*types)(c.cast(obj,c.POINTER(c.POINTER(p))).contents[n])
def ck(status):
    if status<0:raise OSError(hex(status&0xffffffff))
def out(obj,n,types,values):
    result=p();ck(call(obj,n,*types,c.POINTER(p))(obj,*values,c.byref(result)));return result
def release(obj):
    if obj:call(obj,2)(obj)
def query(obj,s):
    return out(obj,0,[p],[c.byref(guid(s))])
ole=c.OleDLL("ole32");ole.CoInitialize(None)
en=p();ck(ole.CoCreateInstance(c.byref(guid("BCDE0395-E52F-467C-8E3D-C4579291692E")),None,1,c.byref(guid("A95664D2-9614-4F35-A746-DE8DB63617E6")),c.byref(en)))
dev=out(en,4,[c.c_int,c.c_int],[0,1])
manager=out(dev,3,[p,w.DWORD,p],[c.byref(guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F")),23,None])
end=time.monotonic()+float(sys.argv[1])
while time.monotonic()<end:
    enum=out(manager,5,[],[]); count=c.c_int()
    ck(call(enum,3,c.POINTER(c.c_int))(enum,c.byref(count)))
    for i in range(count.value):
        ctl=out(enum,4,[c.c_int],[i]); ext=meter=None
        try:
            ext=query(ctl,"BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D")
            pid=w.DWORD();ck(call(ext,14,c.POINTER(w.DWORD))(ext,c.byref(pid)))
            if not pid.value:continue
            proc=psutil.Process(pid.value)
            if proc.name().lower() not in ("python.exe","pythonw.exe"):continue
            if not any("edith.windows_listener" in a for a in proc.cmdline()):continue
            meter=query(ctl,"C02216F6-8C67-4B5B-9D00-D008E73E0064");peak=c.c_float()
            ck(call(meter,3,c.POINTER(c.c_float))(meter,c.byref(peak)))
            if peak.value>0.001:print("EDITH_RENDER",time.time(),pid.value,round(peak.value,4),flush=True)
        except (psutil.Error,OSError):pass
        finally:
            for k in (meter,ext,ctl):release(k)
    release(enum);time.sleep(.15)
for k in (manager,dev,en):release(k)
ole.CoUninitialize()
