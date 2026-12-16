"""Evaluate held-out prefix queries without ever reading production traffic."""
import sys,time,json
from pathlib import Path
import numpy as np
from attention_match import compact, unpack, probs

p=Path(sys.argv[1])
def tensor(name):
    return unpack(np.fromfile(p/name,'u1').reshape(2048,1,8,18))
def queries(name):
    return np.fromfile(p/name,'<f4').reshape(6,256,256).transpose(1,0,2)
k,v=tensor("keys.q4"),tensor("values.q4")
s=float(np.fromfile(p/'scale.f32','<f4')[0])
train,test=queries('fit.f32'),queries('heldout.f32')
assert np.isfinite(s) and not np.array_equal(train,test)
full=compact(k,v,train,len(k),scale=s)
ref=full.attend(test)
assert np.allclose(ref,probs(test@k[:,0].T*s)@v[:,0],atol=2e-5)
def mass(q,k,b):
    return np.logaddexp.reduce(q@k[:,0].T*s+b[:,0],axis=-1)
z=mass(test,k,full.beta)
def report(out):
    err=np.linalg.norm(ref-out,axis=-1)/np.maximum(np.linalg.norm(ref,axis=-1),1e-9)
    return np.round(np.quantile(err,[.5,.9,.99]),5).tolist()
for m,ch,reg,iters in [(410,512,.01,0),(410,512,.01,80),(410,512,.01,256),(410,256,.01,80),(410,128,.01,80),(819,512,.01,80)]:
    start=time.monotonic()
    c=compact(k,v,train,m,ch,s,reg,iters)
    dt=time.monotonic()-start
    pred=c.attend(test)
    ratio=np.exp(mass(test,unpack(c.k),c.beta)-z)
    print(json.dumps(dict(rows=m,iters=iters,chunk=ch,reg=reg,seconds=round(dt,3),
        bytes=c.nbytes,ratio=round(c.nbytes/(len(k)*288),4),l2=report(pred),
        mass_median=round(float(np.median(np.abs(ratio-1))),5))),flush=True)
