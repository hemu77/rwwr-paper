"""Research copies only. Remove one complete block from an exact GGUF, reparse and verify its surviving tensors."""
from pathlib import Path
import hashlib
import json
import re
import struct
from weights import read_directory, digest

SHA="ab27b9bfa375a178d6cba48f3ad892b94b7739659dcc7aae8058ce0ffed6b328"
def namebytes(s):
    b=s.encode()
    return struct.pack("<Q",len(b))+b

def cut(src,out,layer):
    assert type(layer) is int and 0 <= layer < 36 and src.resolve()!=out.resolve() and not out.exists() and digest(src)==SHA
    d=read_directory(src)
    assert d["metadata"]["qwen3.block_count"]==36 and d["metadata"].get("general.alignment",32)==32
    t=d["tensors"]
    with src.open("rb") as f: header=f.read(d["data_offset"])
    first=next(iter(t)); marker=namebytes(first)+struct.pack("<I",len(t[first]["shape"]))
    assert header.count(marker)==1
    prefix=bytearray(header[:header.index(marker)])
    needle=namebytes("qwen3.block_count")+struct.pack("<II",4,36)
    assert prefix.count(needle)==1
    prefix=prefix.replace(needle,needle[:-4]+struct.pack("<I",35))
    records=[]; newoff=0; mapping={}
    for n,desc in t.items():
        m=re.fullmatch(r"blk\.(\d+)\.(.+)",n)
        if m and int(m[1])==layer: continue
        new=f"blk.{int(m[1])-1}.{m[2]}" if m and int(m[1])>layer else n
        assert new not in mapping
        mapping[new]=n
        dims=desc["shape"]
        records.append(namebytes(new)+struct.pack("<I",len(dims))+struct.pack("<"+"Q"*len(dims),*dims)+struct.pack("<IQ",desc["type"],newoff))
        newoff=(newoff+desc["bytes"]+31)//32*32
    assert len(t)-len(records)==len([k for k in t if k.startswith("blk.0.")])>0
    struct.pack_into("<Q",prefix,8,len(records))
    header=bytes(prefix)+b"".join(records)
    sums={}
    with src.open("rb") as f,out.open("xb") as g:
        g.write(header);g.write(bytes((-g.tell())%32))
        for new,old in mapping.items():
            v=t[old];f.seek(v["absolute_offset"]);h=hashlib.sha256()
            left=v["bytes"]
            while left:
                b=f.read(min(left,4<<20));assert b
                h.update(b);g.write(b);left-=len(b)
            sums[new]=h.digest();g.write(bytes((-g.tell())%32))
    dd=read_directory(out)
    assert dd["metadata"]=={**d["metadata"],"qwen3.block_count":35} and dd["tensors"].keys()==mapping.keys()
    with out.open("rb") as f:
        for new,v in dd["tensors"].items():
            old=t[mapping[new]]
            assert (v["type"],v["shape"],v["bytes"])==(old["type"],old["shape"],old["bytes"])
            f.seek(v["absolute_offset"]);h=hashlib.sha256();left=v["bytes"]
            while left:
                b=f.read(min(left,4<<20));assert b
                h.update(b);left-=len(b)
            assert h.digest()==sums[new]
    return dict(block_removed=layer,blocks=35,sha256=digest(out),bytes=out.stat().st_size,retained_verified=len(mapping),removed=len(t)-len(mapping))
