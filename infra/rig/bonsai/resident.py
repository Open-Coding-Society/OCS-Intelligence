"""An opt-in per-layer device cache for post-RoPE Bonsai attention.

The caller owns the model's recurrent state and supplies absolute positions.
One instance per attention layer and sequence. All calls use the current GPU.
"""
import ctypes as ct
import numpy as np
from attention_match import pack
from match_gpu import lib,rt,check,S,P

class Resident:
    def __init__(self, cache, tail_capacity):
        n,h=cache.beta.shape
        if n<1 or cache.logical<n or h<1 or cache.k.shape!=(n,h,8,18) or cache.k.shape!=cache.v.shape:
            raise ValueError('expected 256-dimensional packed heads')
        if tail_capacity<3 or not np.isfinite(cache.beta).all() or cache.scale<=0:
            raise ValueError('capacity, bias or scale')
        self.h=h
        self.scale=cache.scale
        self.prefix=n
        self.logical=cache.logical
        self.capacity=tail_capacity
        self.tail=0
        self.buffers=[]
        self.row=144*h
        self.device=ct.c_int()
        check(rt.cudaGetDevice(ct.byref(self.device)))
        try:
            self.k=self._allocate((n+tail_capacity)*self.row)
            self.v=self._allocate((n+tail_capacity)*self.row)
            self.beta=self._allocate(4*n*h)
            self.query=self._allocate(3*h*6*256*4)
            self.output=self._allocate(3*h*6*256*4)
            self.work=self._allocate(lib.workspace(n+tail_capacity,h,3))
            self._put(self.k,cache.k,'u1')
            self._put(self.v,cache.v,'u1')
            self._put(self.beta,cache.beta,'f4')
        except Exception:
            self.close()
            raise

    def _check(self):
        gpu=ct.c_int()
        check(rt.cudaGetDevice(ct.byref(gpu)))
        if gpu.value!=self.device.value or not self.buffers:
            raise RuntimeError('closed or wrong device')

    def _allocate(self,n):
        p=P()
        check(rt.cudaMalloc(ct.byref(p),S(n)))
        self.buffers.append(p)
        return p

    @staticmethod
    def _put(ptr,a,dtype,offset=0):
        b=np.ascontiguousarray(a,dtype=dtype)
        check(rt.cudaMemcpy(P(ptr.value+offset),P(b.ctypes.data),S(b.nbytes),1))

    @property
    def position(self):
        return self.logical+self.tail

    def rewind(self,position):
        self._check()
        if not self.logical<=position<=self.position:
            raise ValueError('rewind cannot cross the compacted prefix')
        self.tail=position-self.logical

    def decode(self,position,q,k,v):
        self._check()
        if position!=self.position:
            raise ValueError('non-contiguous absolute position')
        steps=len(q)
        if steps not in (1,2,3) or self.tail+steps>self.capacity:
            raise ValueError('invalid verification width or exact tail full')
        if k.shape!=v.shape or k.shape!=(steps,self.h,256) or q.shape!=(steps,6*self.h,256):
            raise ValueError('input layout')
        if not np.isfinite(q).all(): raise ValueError('invalid query')
        offset=(self.prefix+self.tail)*self.row
        self._put(self.k,pack(k),'u1',offset)
        self._put(self.v,pack(v),'u1',offset)
        self._put(self.query,q,'f4')
        check(lib.match_decode(self.k,self.v,self.beta,self.query,self.prefix+self.tail+steps,
                               self.h,self.prefix,steps,self.scale,self.work,self.output,None))
        out=np.empty(q.shape,'f4')
        check(rt.cudaMemcpy(P(out.ctypes.data),self.output,S(out.nbytes),2))
        if not np.isfinite(out).all(): raise FloatingPointError('invalid attention')
        self.tail+=steps
        return out

    def close(self):
        if self.buffers:
            self._check()
            while self.buffers: check(rt.cudaFree(self.buffers.pop()))

    def __enter__(self): return self
    def __exit__(self,*_): self.close()
