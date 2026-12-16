"""CUDA reference harness, only synthetic or offline K/V. No model traffic."""
import ctypes as c
from pathlib import Path
import numpy as np
from attention_match import pack,unpack,Compact

P,I,F,S=c.c_void_p,c.c_int,c.c_float,c.c_size_t
lib=c.CDLL(str(Path(__file__).with_name("match_decode.so").resolve()))
lib.workspace.argtypes=[I,I,I]
lib.workspace.restype=S
lib.match_decode.argtypes=[P,P,P,P,I,I,I,I,F,P,P,P]
rt=c.CDLL("libcudart.so.12")
def check(rc):
    if rc: raise RuntimeError(f'CUDA error {rc}')

def timed(cache,query,tail,repeats=8):
    k,v=tail
    steps,heads,d=query.shape
    prefix,h=cache.beta.shape
    assert 1<=steps<=3 and heads==6*h and d==256 and len(k)>=steps
    assert k.shape==v.shape and k.shape[1:]==(h,256)
    n=prefix+len(k)
    owned=[]
    def device(size):
        ptr=P()
        check(rt.cudaMalloc(c.byref(ptr),S(size)))
        owned.append(ptr)
        return ptr
    def upload(x):
        a=np.ascontiguousarray(x)
        ptr=device(a.nbytes)
        check(rt.cudaMemcpy(ptr,P(a.ctypes.data),S(a.nbytes),1))
        return ptr
    out=np.empty(query.shape,'f4')
    try:
        scratch=device(lib.workspace(n,h,steps))
        dst=device(out.nbytes)
        args=(upload(np.concatenate([cache.k,pack(k)])),
              upload(np.concatenate([cache.v,pack(v)])),
              upload(cache.beta.astype('f4')),upload(query.astype('f4')),
              n,h,prefix,steps,cache.scale,scratch,dst,None)
        for _ in range(2): check(lib.match_decode(*args))
        check(rt.cudaDeviceSynchronize())
        begin,end=P(),P()
        check(rt.cudaEventCreate(c.byref(begin)))
        check(rt.cudaEventCreate(c.byref(end)))
        try:
            check(rt.cudaEventRecord(begin,None))
            for _ in range(repeats):check(lib.match_decode(*args))
            check(rt.cudaEventRecord(end,None))
            check(rt.cudaEventSynchronize(end))
            ms=F()
            check(rt.cudaEventElapsedTime(c.byref(ms),begin,end))
        finally:
            rt.cudaEventDestroy(begin)
            rt.cudaEventDestroy(end)
        check(rt.cudaMemcpy(P(out.ctypes.data),dst,S(out.nbytes),2))
        return out,ms.value/repeats
    finally:
        for ptr in owned: rt.cudaFree(ptr)

if __name__=='__main__':
    import sys
    from attention_match import compact
    p=Path(sys.argv[1])
    def read(n):
        return unpack(np.fromfile(p/n,'u1').reshape(2048,1,8,18))
    def queries(n):
        return np.fromfile(p/n,'<f4').reshape(6,256,256).transpose(1,0,2)
    cache=compact(read('keys.q4'),read('values.q4'),queries('fit.f32'),410)
    q=queries('heldout.f32')
    rng=np.random.default_rng(1536)
    for n,h,steps in [(410,1,3),(410,1,1),(5120,4,3),(25600,4,3)]:
        # Repeat only for shape/timing checks, never score this as a real long prompt.
        idx=np.arange(n)%410
        copies=lambda x:np.repeat(x[idx],h,axis=1)
        cache2=Compact(copies(cache.k),copies(cache.v),copies(cache.beta),n*5,cache.scale)
        query=np.tile(q[:steps],(1,h,1))
        tail=tuple(unpack(pack(rng.standard_normal((steps,h,256),dtype='f4'))) for _ in range(2))
        out,ms=timed(cache2,query,tail)
        ref=cache2.attend(query,tail)
        err=float(np.max(np.abs(ref-out)))
        print('prefix',n,'kv_heads',h,'queries',steps,'kernel_ms',round(ms,4),'max_abs_error',err,flush=True)
        assert np.allclose(out,ref,atol=2e-4,rtol=2e-4)

    from resident import Resident
    with Resident(cache2,10) as gpu:
        first=gpu.decode(cache2.logical,query,*tail)
        np.testing.assert_allclose(first,ref,rtol=2e-4,atol=2e-4)
        gpu.rewind(cache2.logical+1)
        second=gpu.decode(cache2.logical+1,query[1:],tail[0][1:],tail[1][1:])
        np.testing.assert_allclose(second,ref[1:],rtol=2e-4,atol=2e-4)
        assert gpu.position==128003
        print('resident prefix, 3-row MTP, reject and rewind, 2-row retry passed',flush=True)
