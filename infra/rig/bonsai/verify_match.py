"""Run with numpy and scipy. Invariants for grouped, ragged and causal inputs."""
import numpy as np
from attention_match import compact,pack,unpack,probs

rng=np.random.default_rng(420)
def rand(*shape): return rng.standard_normal(shape,dtype='f4')
def quant(x): return unpack(pack(x))
k,v=quant(rand(513,2,64)),quant(rand(513,2,64))
q=rand(3,12,64)
suffix=(quant(rand(9,2,64)),quant(rand(9,2,64)))
full=compact(k,v,None,len(k))
out=full.attend(q,suffix)
for i in range(3):
    for j in range(12):
        a,b=[np.vstack([x[:,j//6],y[:7+i,j//6]]) for x,y in zip((k,v),suffix)]
        np.testing.assert_allclose(out[i,j],probs(q[i,j]@a.T/8)@b,rtol=2e-4,atol=1e-5)
cal=rand(32,12,64)
short=compact(k,v,lambda start,stop:cal,103,chunk=128)
assert short.logical==513 and len(short.beta)==103 and np.isfinite(short.beta).all()
altered=(suffix[0].copy(),suffix[1].copy())
for x in altered: x[-1]+=10
np.testing.assert_allclose(short.attend(q,suffix)[:2],short.attend(q,altered)[:2],atol=1e-6)
# A repeated constant block needs log(multiplicity) to compete with an exact suffix.
k0=np.zeros((100,2,64),'f4')
v0=np.ones_like(k0)
s0=(np.zeros((3,2,64),'f4'),np.zeros((3,2,64),'f4'))
c=compact(k0,v0,cal,20,20,reg=1e-6)
np.testing.assert_allclose(c.attend(q,s0)[:,0,0],100/(100+np.arange(1,4)),atol=1e-4)
print('grouped, ragged, causal, mass and Q4 checks passed')
