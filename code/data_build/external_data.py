from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import ast,hashlib,io,json,re
import requests,pyarrow.parquet as pq
P=Path(__file__).resolve().parent
def h(s):return hashlib.sha256(s if isinstance(s,bytes) else s.encode()).hexdigest()
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"))
def save(n,x):
    b=(canonical(x)+"\n").encode();p=P/n
    if p.exists(): assert p.read_bytes()==b,n
    else:
        with p.open("xb") as f:f.write(b)
def url(n,rev,file):return f"https://huggingface.co/datasets/{n}/resolve/{rev}/{file}"
def faith(kind):
    name="Salesforce/FaithEval-"+kind+"-v1.0"
    meta=requests.get("https://huggingface.co/api/datasets/"+name,timeout=20);meta.raise_for_status();rev=meta.json()["sha"]
    pp=[a["rfilename"] for a in meta.json()["siblings"] if a["rfilename"].endswith(".parquet")];assert len(pp)==1
    z=requests.get(url(name,rev,pp[0]),timeout=55);z.raise_for_status();assert len(z.content)<35000000
    rows=pq.read_table(io.BytesIO(z.content)).to_pylist()
    return rows,{"name":name,"revision":rev,"file":pp[0],"sha256":h(z.content),"population_size":len(rows),"license_metadata":(meta.json().get("cardData") or {}).get("license")}
def cbwin(x):
    i,start,size,n=x; end=min(n-1,start+size-1)
    z=requests.get(CB,headers={"Range":f"bytes={start}-{end}"},timeout=30);z.raise_for_status()
    assert z.status_code==206 and z.headers["Content-Range"]==f"bytes {start}-{end}/{n}" and len(z.content)==end-start+1
    pieces=z.content.split(b"\n");picked=[]
    for line in pieces[(1 if start else 0):-1]:
        r=json.loads(line)
        if type(r.get("options"))==str: opts=ast.literal_eval(r["options"])
        else:opts=r["options"]
        if not (type(opts)==list and len(opts)==4 and len(set(opts))==4 and all(isinstance(o,str) and o.strip() for o in opts)):continue
        gold,wrong=r["correct_option"],r["replace_option"]
        if not (gold in list("ABCD") and wrong in list("ABCD") and gold!=wrong and opts[ord(gold)-65]==r["object"] and opts[ord(wrong)-65]==r["replaced_object"]):continue
        ev,ev2=r["default_evidence"],r["misinformation_conflict_evidence_evidence"]
        if not all(isinstance(v,str) and 40<len(v)<=12000 for v in (ev,ev2)):continue
        if r["object"].lower() not in ev.lower() or r["replaced_object"].lower() not in ev2.lower():continue
        picked.append((h(line),r,opts))
    return picked,dict(start=start,end=end,sha256=h(z.content),eligible=len(picked))
CBREV="b3b12e1dba7097151312c29c13e2a76f47d726c9";CB=url("Warrieryes/CB_qa",CBREV,"QA_dataset.json")
def main():
    bundle=[];keys=[];sources={};seen=set()
    def add(dataset,subset,cluster,q,ctx,options,answer,identity):
        rid=h(canonical([dataset,subset,identity]))[:24]; assert rid not in {r["id"] for r in bundle}
        assert (answer in options if options else bool(answer)) and all(v.strip() for v in options.values())
        bundle.append(dict(id=rid,question=q,context=ctx,choices=options));keys.append(dict(id=rid,dataset=dataset,subset=subset,source_id=identity,cluster=cluster,answer=answer))
    for kind in ("counterfactual","inconsistent","unanswerable"):
        rows,meta=faith(kind);sources[kind]=meta;cnt=0
        for r in sorted(rows,key=lambda r:h("qb05-faith-412|"+kind+"|"+str(r.get("id",r.get("qid"))))):
            q=r["question"]; identity=str(r.get("id",r.get("qid")));opts={}
            if not identity or q.strip().casefold() in seen or not r["context"].strip() or len(r["context"])>18000:continue
            if kind=="counterfactual":
                opts=dict(zip(r["choices"]["label"],r["choices"]["text"]));ans=r["answerKey"]
                if ans not in opts or opts[ans].strip()!=r["answer"].strip():continue
            elif kind=="inconsistent":
                ans=r["answers"]
                if type(ans)!=list or len(set(ans))!=len(ans) or len(ans)<2 or not all(type(v)==str and v.strip() and "|" not in v for v in ans):continue
            else:
                if "unknown" not in [v.lower() for v in r["answers"]]:continue
                ans="UNKNOWN"
            add("FaithEval",kind,identity,q,r["context"],opts,ans,identity);seen.add(q.strip().casefold());cnt+=1
            if cnt==100:break
        assert cnt==100,(kind,cnt)
    q=requests.get(CB,headers={"Range":"bytes=0-0"},timeout=20);q.raise_for_status();assert q.status_code==206
    n=int(q.headers["Content-Range"].split("/")[-1]);size=320000;w=32
    with ThreadPoolExecutor(max_workers=3) as pool:res=list(pool.map(cbwin,[(i,int((n-size)*i/(w-1)),size,n) for i in range(w)]))
    allrows=[x for p,_ in res for x in p];subjects=set()
    for sha,r,opts in sorted(allrows,key=lambda a:h("qb05-cb-412|"+a[0])):
        sub=r["subject"].strip().casefold();q=r["question"]
        if sub in subjects or q.strip().casefold() in seen:continue
        alt=len(subjects)%2
        add("ConflictBank",("default","misinformation")[alt],sub,q,r[("default_evidence","misinformation_conflict_evidence_evidence")[alt]],dict(zip("ABCD",opts)),r[("correct_option","replace_option")[alt]],sha)
        subjects.add(sub);seen.add(q.strip().casefold())
        if len(subjects)==300:break
    assert len(subjects)==300 and len(bundle)==len(seen)==600,(len(subjects),len(bundle))
    sources["ConflictBank"]=dict(name="Warrieryes/CB_qa",revision=CBREV,file="QA_dataset.json",total_bytes=n,windows=[t for _,t in res],license="not asserted: see source terms before redistribution")
    bundle.sort(key=lambda r:h("qb05-order-412|"+r["id"]));keys.sort(key=lambda x:x["id"])
    save("external-requests.json",bundle);save("external-restricted-key.json",keys);save("external-sources.json",sources)
    print("600 unique questions, 300 each; support, choices, published labels and source revisions verified")
if __name__=="__main__":main()
