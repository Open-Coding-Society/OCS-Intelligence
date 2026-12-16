from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text()
s=s[s.index('#include <cuda_runtime.h>'):s.index('// A warp evaluates')]+s[s.index('__global__ void combine'):s.index('extern "C" size_t workspace')]
s=s.replace('const float *bias','const half *mask').replace('int prefix,float scale','int maskStride,int tstride,int hstride,float scale')
s=s.replace('q[j*D+d]','q[(col/G)*tstride+(head*G+col%G)*hstride+d]').replace('        int j=(col/G*h+head)*G+col%G;\n','',1)
s=s.replace('        float beta=base+r<prefix?bias[row]:0.f;','').replace('base+r<n-Steps+1+col/G?sum*scale+beta','base+r<n?sum*scale+__half2float(mask[(col/G)*maskStride+base+r])')
assert 'prefix' not in s and 'bias' not in s
Path('gqa.cu').write_text('#include "common.cuh"\n'+s+'\n#include "gqa_wrap.cuh"\n')

# Add both trial libraries to the copied launcher without touching the harness.
launcher = Path('trial/launch.py')
source = launcher.read_text()
original = "base/'tracked.so'"
candidate = "base/'gqa.so',base/'packed.so'," + original
if source.count(candidate) != 1:
    if source.count(original) != 1 or "base/'packed.so'" in source or "base/'gqa.so'" in source:
        raise ValueError('Unexpected trial launcher library list')
    source = source.replace(original, candidate)
    compile(source, str(launcher), 'exec')
    launcher.write_text(source)
