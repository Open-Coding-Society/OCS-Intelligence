"""Memory and position stress test only. Repeats an offline capture, never a model-quality score."""
import sys,time
from pathlib import Path
import numpy as np
from attention_match import compact,unpack
p=Path(sys.argv[1])
def source(name):
    return unpack(np.fromfile(p/name,'u1').reshape(2048,1,8,18))
queries=np.fromfile(p/'fit.f32','<f4').reshape(6,256,256).transpose(1,0,2)
n=128000
index=np.arange(n)%2048
k,v=source('keys.q4')[index],source('values.q4')[index]
start=time.monotonic()
c=compact(k,v,queries,25600,128,iters=80)
elapsed=time.monotonic()-start
assert len(c.k)==25600 and c.logical==n and c.nbytes==25600*292
q=np.fromfile(p/'heldout.f32','<f4').reshape(6,256,256).transpose(1,0,2)[:3]
out=c.attend(q,(k[:3],v[:3]))
assert out.shape==q.shape and np.isfinite(out).all()
print('tiled shape only',n,len(c.k),'1 KV head / bytes',n*288,c.nbytes,'fit_s',round(elapsed,2))
