"""Mask head output columns in the original packed Q4_K. Independent verification uses upstream dequantize."""
import hashlib
from pathlib import Path
import numpy as np
from weights import read_directory,digest
from sweep_cut import SHA

class Mask:
    def __init__(self,src):
        from reference.quants import dequantize
        from reference.constants import GGMLQuantizationType
        self.decode=lambda b: dequantize(np.frombuffer(b,'u1').reshape(2560,16*144),GGMLQuantizationType.Q4_K).reshape(2560,32,128)
        self.src=src;assert digest(src)==SHA
        d=read_directory(src);md=d['metadata']
        assert [md['qwen3.attention.'+k] for k in ('head_count','head_count_kv','key_length','value_length')]==[32,8,128,128]
        v=d['tensors']['blk.24.attn_output.weight'];assert v['shape']==[4096,2560] and v['type']==12 and v['bytes']==2560*16*144
        self.start=v['absolute_offset']; self.n=v['bytes']
        with src.open('rb') as f:f.seek(self.start);self.original=f.read(self.n)
        self.base=self.decode(self.original);assert np.isfinite(self.base).all() and (np.abs(self.base).max(axis=(0,2))>0).all()
    def create(self,out,heads):
        ids=sorted(set(heads));assert len(ids)==len(heads) and all(type(i)==int and 0<=i<32 for i in ids)
        a=np.frombuffer(self.original,'u1').copy().reshape(2560,16,144)
        for i in ids:
            scales=a[:,i//2,4:16]
            if i%2==0:scales[:,:8]&=192
            else:scales[:,:8]&=63;scales[:,8:]=0
        b=a.tobytes(); got=self.decode(b)
        for i in range(32):
            if i in ids:assert np.count_nonzero(got[:,i,:])==0
            else:assert np.array_equal(got[:,i,:],self.base[:,i,:])
        assert out.parent==self.src.parent and out!=self.src and not out.exists()
        h=hashlib.sha256(); srcsha=hashlib.sha256()
        with self.src.open('rb') as f,out.open('xb') as g:
            def segment(n):
                while n:
                    v=f.read(min(8<<20,n));assert v;g.write(v);h.update(v);srcsha.update(v);n-=len(v)
            segment(self.start);old=f.read(self.n);assert old==self.original
            srcsha.update(old);g.write(b);h.update(b);segment(self.src.stat().st_size-self.start-self.n)
            assert not f.read(1)
        sh=h.hexdigest();assert srcsha.hexdigest()==SHA and digest(out)==sh and ((not ids)==(sh==SHA))
        return dict(sha256=sh,heads=ids,offset=self.start,bytes=self.n,packed_bytes_changed=int(np.count_nonzero(np.frombuffer(self.original,'u1')!=np.frombuffer(b,'u1'))),decoded_coefficients_checked=got.size,outside_copied_identically=True)
