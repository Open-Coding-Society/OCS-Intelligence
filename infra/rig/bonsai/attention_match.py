"""Chunked Attention Matching for post-RoPE Q4_0 KV, including append-only decoding.

K,V: [tokens,kv_heads,head_dim]. Q: [queries,query_heads,head_dim], grouped by
KV head. Supply reference queries from AFTER the chunk (no future-token leakage).
The recurrent state and the absolute next position stay external and unmodified.
"""
from dataclasses import dataclass
import numpy as np
from scipy.linalg import solve
from scipy.optimize import nnls


def pack(x):
    x=np.ascontiguousarray(x,dtype=np.float32)
    if x.shape[-1]%32 or not np.isfinite(x).all():
        raise ValueError('invalid Q4_0 input')
    rows=x.reshape(-1,32)
    peak=rows[np.arange(len(rows)),np.abs(rows).argmax(1)]
    scale=peak/(-8)
    q=np.divide(rows,scale[:,None],out=np.zeros_like(rows),where=scale[:,None]!=0)
    q=np.clip(np.floor(q+8.5),0,15).astype('u1')
    d=scale.astype('<f2')
    if not np.isfinite(d).all(): raise ValueError('Q4 scale overflow')
    return np.column_stack([d.view('u1').reshape(-1,2),q[:,:16]|(q[:,16:]<<4)]).reshape(*x.shape[:-1],-1,18)


def unpack(blocks):
    x=np.ascontiguousarray(blocks,dtype='u1')
    b=x.reshape(-1,18)
    d=b[:,:2].copy().view('<f2').astype('f4')
    q=np.hstack([b[:,2:]&15,b[:,2:]>>4]).astype('f4')-8
    return (q*d).reshape(*x.shape[:-2],-1)


def probs(x):
    z=np.exp(x-x.max(axis=-1,keepdims=True))
    return z/z.sum(axis=-1,keepdims=True)


@dataclass
class Compact:
    k: np.ndarray
    v: np.ndarray
    beta: np.ndarray
    logical: int
    scale: float

    @property
    def nbytes(self):
        return self.k.nbytes+self.v.nbytes+self.beta.nbytes

    def attend(self, q, suffix=None):
        """Reference decode, including causal attention to newly appended rows."""
        k,v=unpack(self.k),unpack(self.v)
        n,h,d=k.shape
        if q.ndim!=3 or q.shape[1]%h or q.shape[2]!=d: raise ValueError('query layout')
        if suffix is not None:
            a,b=suffix
            if a.shape!=b.shape or a.shape[1:]!=(h,d) or len(a)<len(q): raise ValueError('suffix layout')
            k=np.concatenate([k,a]);v=np.concatenate([v,b])
        out=np.empty_like(q,dtype=np.float32)
        g=q.shape[1]//h
        for i in range(h):
            group=slice(i*g,(i+1)*g)
            z=q[:,group]@k[:,i].T*self.scale
            z[:,:,:n]+=self.beta[:,i]
            if suffix is not None:
                mask=np.arange(len(a))[None,:]>np.arange(len(q))[:,None]+len(a)-len(q)
                z[:,:,n:]=np.where(mask[:,None,:],-np.inf,z[:,:,n:])
            out[:,group]=probs(z)@v[:,i]
        return out


def projected_weights(a,lam,iters):
    """Diagonally preconditioned, projected NNLS with a safe spectral step."""
    gram=a.T@a
    gram.flat[::len(gram)+1]+=lam
    rhs=a.sum(axis=0)+lam
    diag=np.sqrt(gram.diagonal())
    mat=gram/diag[:,None]/diag[None,:]
    rhs=rhs/diag
    # Nonnegative symmetric matrix. Its maximum row sum bounds its norm.
    step=1./mat.sum(axis=1).max()
    w=y=diag.copy()
    for i in range(iters):
        new=np.maximum(y+step*(rhs-mat@y),0)
        y=new+(i/(i+3))*(new-w)
        w=new
    return w/diag


def fit_one(k,v,q,scale,m,reg,iters):
    # Normalize each equation by its reference mass. Minimize relative error.
    p=probs(q.astype('f4' if iters else 'f8')@k.T*scale)
    idx=np.argpartition(np.square(p).mean(axis=0),-m)[-m:]
    idx.sort()
    a=p[:,idx]
    # Bias toward unit weights for poorly constrained, low-attention keys.
    lam=reg*np.square(a).sum()/m+1e-12
    if iters:
        w=projected_weights(a,lam,iters)
    else:
        w,_=nnls(np.vstack((a,np.sqrt(lam)*np.eye(m))),
                 np.r_[np.ones(len(q)),np.full(m,np.sqrt(lam))],maxiter=10*m)
    w=np.maximum(w,1e-6)
    c=a*w
    c/=c.sum(axis=1,keepdims=True)
    gram=c.T@c
    ridge=reg*gram.trace()/m+1e-10
    gram.flat[::m+1]+=ridge
    # Tikhonov fit with the original values as the prior.
    dv=solve(gram,c.T@(p@v-c@v[idx]),assume_a='pos')
    return k[idx],v[idx]+dv,np.log(w)


def compact(k,v,refs,budget,chunk=512,scale=None,reg=0.01,iters=0):
    k=np.asarray(k,dtype='f4'); v=np.asarray(v,dtype='f4')
    if k.ndim!=3 or k.shape!=v.shape or not np.isfinite(k).all() or not np.isfinite(v).all():
        raise ValueError('bad KV')
    n,h,d=k.shape
    scale=float(scale if scale is not None else d**-0.5)
    if min(n,h,d,chunk)<=0 or d%32 or not np.isfinite(scale) or scale<=0 or reg<0 or iters<0:
        raise ValueError('bad layout or parameters')
    if not (1<=budget<=n) or budget<(n+chunk-1)//chunk: raise ValueError('bad budget')
    if budget==n:
        return Compact(pack(k),pack(v),np.zeros((n,h),'f4'),n,scale)
    ks=np.empty((budget,h,d),'f4');vs=np.empty_like(ks);beta=np.empty((budget,h),'f4')
    for start in range(0,n,chunk):
        stop=min(n,start+chunk)
        lo=start*budget//n
        hi=stop*budget//n
        q=refs(start,stop) if callable(refs) else refs
        if q.ndim!=3 or q.shape[1]%h or q.shape[2]!=d or not np.isfinite(q).all():
            raise ValueError('bad reference query layout')
        g=q.shape[1]//h
        if len(q)*g<hi-lo: raise ValueError('not enough calibration queries')
        for head in range(h):
            qq=q[:,head*g:(head+1)*g].reshape(-1,d)
            ks[lo:hi,head],vs[lo:hi,head],beta[lo:hi,head]=fit_one(
                k[start:stop,head],v[start:stop,head],qq,scale,hi-lo,reg,iters)
    return Compact(pack(ks),pack(vs),beta,n,scale)
