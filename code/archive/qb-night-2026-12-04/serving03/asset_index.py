"""Metadata-only: lock tokenizer/config files as well as reader weight digests. Never download weights."""
import json,re,urllib.request
from pathlib import Path,PurePosixPath
HERE=Path(__file__).resolve().parent
SAFE_META={"config.json","generation_config.json","tokenizer_config.json","special_tokens_map.json",
    "tokenizer.json","tokenizer.model","tekken.json","vocab.json","merges.txt","added_tokens.json",
    "chat_template.jinja","chat_template.json","model.safetensors.index.json","preprocessor_config.json",
    "processor_config.json","params.json","README.md","LICENSE","LICENSE.md","LICENSE.txt"}
def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"QB-Night/0.3 metadata check"}),timeout=14) as res:
        b=res.read(4_000_001)
    if len(b)>4_000_000:raise ValueError("metadata quota exceeded")
    return json.loads(b)
def main():
    cat=json.loads((HERE.parent/"verification02/reader-catalog.json").read_bytes())
    out=[]
    for rec in cat:
        repo=rec["repo"];rev=rec["revision"];assert re.fullmatch(r"[0-9a-f]{40}",rev)
        meta=fetch(f"https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true")
        if meta["sha"]!=rev or meta["gated"] is not False:raise ValueError("identity or access changed")
        selected=rec["selected_weight_files"]; assets={}
        for row in meta["siblings"]:
            f=row["rfilename"]
            if f not in selected and (f not in SAFE_META or (rec["format"]=="q4" and f not in {"README.md","LICENSE","LICENSE.md","LICENSE.txt"})):continue
            if PurePosixPath(f).name!=f or not re.fullmatch(r"[a-zA-Z0-9_.-]+",f):raise ValueError("unsafe or nested asset path")
            lfs=row.get("lfs");ident=lfs["sha256"] if lfs else row["blobId"]
            if f in selected and (ident!=selected[f]["sha256"] or row["size"]!=selected[f]["bytes"]):raise ValueError("weight metadata drift")
            if not re.fullmatch("[0-9a-f]{"+str(64 if lfs else 40)+"}",ident):raise ValueError("bad object ID")
            assets[f]={"bytes":row["size"],"hash":ident,"algorithm":"sha256" if lfs else "git-blob-sha1",
                       "purpose":"weight" if f in selected else "ancillary"}
        if set(selected)-set(assets) or (rec["format"]=="bf16" and not {"config.json","tokenizer_config.json"}.issubset(assets)):raise ValueError("incomplete source inventory")
        out.append(dict(repo=repo,revision=rev,reader=rec["reader"],format=rec["format"],assets=assets,
                        expected_bytes=sum(a["bytes"] for a in assets.values())))
    with (HERE/"asset-index.json").open("x",encoding="utf8") as f:json.dump(out,f,indent=2)
    print([(r["reader"],r["format"],len(r["assets"]),r["expected_bytes"]) for r in out])
if __name__=="__main__":main()
