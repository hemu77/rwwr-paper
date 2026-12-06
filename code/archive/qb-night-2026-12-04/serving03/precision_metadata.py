"""Read small public revision metadata/config; no weight bytes. Counts are publisher/index claims."""
from pathlib import Path
import json
from asset_index import fetch
P=Path(__file__).resolve().parent
if __name__=="__main__":
    out=[]
    for r in json.loads((P/"asset-index.json").read_bytes()):
        if r["format"]!="bf16":continue
        repo,rev=r["repo"],r["revision"]
        info=fetch(f"https://huggingface.co/api/models/{repo}/revision/{rev}")
        cfg=fetch(f"https://huggingface.co/{repo}/raw/{rev}/config.json")
        if info["sha"]!=rev:raise ValueError("revision drift")
        st=info["safetensors"];counts=st["parameters"]
        if sum(counts.values())!=st["total"] or "BF16" not in counts:raise ValueError("metadata not consistent with BF16 designation")
        textcfg=cfg.get("text_config",cfg)
        out.append({"repo":repo,"revision":rev,"url":f"https://huggingface.co/{repo}/tree/{rev}",
                    "scope":"repository-wide indexed tensor elements; not active text-only parameter counts or observed GPU arithmetic",
                    "reported_dtype_elements":counts,"reported_total":st["total"],"architecture":cfg.get("architectures"),"model_type":cfg.get("model_type"),
                    "vision_config_present":isinstance(cfg.get("vision_config"),dict),
                    "text_width":textcfg.get("hidden_size"),"text_blocks":textcfg.get("num_hidden_layers")})
    with (P/"precision-metadata.json").open("x",encoding="utf8") as f:json.dump(out,f,indent=2)
    print([(r["repo"],r["reported_dtype_elements"],r["text_blocks"],r["vision_config_present"]) for r in out])
