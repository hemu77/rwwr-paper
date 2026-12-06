from pathlib import Path
for p in sorted((Path.cwd()/"qbext05").glob("*-server.log")):
    lines=p.read_text(errors="replace").splitlines();print(p.name,len(lines))
    for s in lines:
        t=s.casefold()
        if any(word in t for word in ["error","exception","killed","fail","import","unsupported","missing","nvcc","denied","not found","core dumped","fatal","cc1plus","out of memory","warning:"]) and not any(word in t for word in ["traceback","utils.py","raise runtimeerror","engine core initialization failed"," failed core proc", "importlib","api_server.py","engine_startup","failed to start.","wrapper.py"]):print(s[-550:])
    print("end")
