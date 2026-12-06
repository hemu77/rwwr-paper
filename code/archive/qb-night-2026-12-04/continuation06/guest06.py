"""One owner, missing reader blocks only. Guest-only; never import a scorer or a label."""
import concurrent.futures as cf
import json, os, signal, subprocess as sp, sys, time
from pathlib import Path


def main():
    assert sys.platform == "linux" and Path("/dev/nvidiactl").exists()
    base = Path.cwd()
    out = base / "qbext05"
    out.mkdir(exist_ok=True)
    # A notebook rerun must not start a concurrent campaign.
    with (out/"owner06.lock").open("x") as f:
        f.write(str(os.getpid()))
    t0 = time.monotonic()
    deadline = t0 + 3 * 3600 + 44 * 60
    results = {}
    def save(stage):
        p = out/"completion-supervisor.json"
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps({"stage":stage,"elapsed_s":int(time.monotonic()-t0),
                                   "blocks":results,"utc":time.time()},indent=2))
        os.replace(tmp,p)
    save("provision")
    keeper = sp.Popen([sys.executable,"-u","guest_preserve_frozen.py"],stdout=(out/"snapshot06.log").open("a"),stderr=sp.STDOUT)
    try:
        import guest_setup
        guest_setup.run()
        from additional_backend import blocks
        from guest_q4 import plan, serve
        from guest_run import read
        cfg=read(out/"env-ready.json")
        bindir=Path(cfg["scratch"])/"venv/bin"
        os.environ.update(PATH=str(bindir)+":"+os.environ["PATH"], MAX_JOBS="1",
                          TORCHINDUCTOR_COMPILE_THREADS="1",TOKENIZERS_PARALLELISM="false")
        assets={(a["reader"],a["format"]):a for a in read(base/"asset-index.json")}
        rows=plan()
        # Only the completed keys, never the old responses or a grading key.
        skip={tuple(x) for x in read(base/"qwen3-on-completed-ids.json")}
        def run(name, fn):
            if time.monotonic()>=deadline:
                results[name]={"status":"time cut"};save(name);return
            save("running "+name)
            try:
                fn()
                results[name]={"status":"worker returned; grade actual terminal rows only"}
            except Exception as e:
                results[name]={"status":"failed","type":type(e).__name__,"detail":str(e)[-1300:]}
            save(name)
        def bf(f,on):
            selected=[(g,r) for g,r in rows if (r["id"],r["arm"],r["logical_sha256"]) not in skip] if (f,on)==("qwen3",True) else rows
            blocks(selected,assets[f,"bf16"],on,deadline)
        def q4(f,on):
            serve(assets[f,"q4"],[on],rows,deadline)
        # Do NOT contend for the guest's RAM with concurrent CUDA compilation when starting Qwen3.5.
        run("qwen35/bf16/off",lambda:bf("qwen35",False))
        def build():
            sp.run([sys.executable,"-u","guest_q4_build.py"],check=True,timeout=max(1,min(3950,deadline-time.monotonic())))
            assert (out/"q4-build.json").is_file()
        run("q4-build",build)
        if (out/"q4-build.json").is_file():
            for fam in ("qwen35","qwen3","ministral"):
                run(fam+"/q4/off",lambda f=fam:q4(f,False))
        run("qwen3/bf16/on",lambda:bf("qwen3",True))
        run("qwen35/bf16/on",lambda:bf("qwen35",True))
        if (out/"q4-build.json").is_file():
            for fam in ("qwen3","qwen35"):
                run(fam+"/q4/on",lambda f=fam:q4(f,True))
        save("finished; audit actual rows")
    except Exception as e:
        results["campaign"]={"type":type(e).__name__,"detail":str(e)[-600:]}
        save("fatal")
        raise
    finally:
        keeper.terminate()
        keeper.wait(timeout=15)
        sp.run([sys.executable,"guest_preserve_frozen.py","--once"],check=True,timeout=80)

if __name__=="__main__":
    main()
