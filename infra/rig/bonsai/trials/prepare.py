from pathlib import Path
import sys
cu=Path(sys.argv[1])
out=Path('ggml/src/ggml-cuda')
p='mmq-load-tiles.cuh'
s=(cu/p).read_text()
a=s.index('        // Branch-free unpack: all 8 lanes')
b=s.index('    }\n\n    constexpr int scale_entries_per_block = QK_PTQ1_0',a)
s=s[:a]+'''        uint32_t word=bxi->w[lane];
#pragma unroll
        for(int t=0;t<4;t++)
            row[lane+8*t]=__vsub4((word>>(2*t))&0x03030303,0x01010101);
'''+s[b:]
(out/p).write_text(s.replace('const block_ptq1_0 * bxi = (const block_ptq1_0 *)','const OcsBlock * bxi = (const OcsBlock *)'))
Path('pt.cu').write_text('''#include "common.cuh"
#include "ocs.cuh"
#define mul_mat_q_case ocs_mul_mat_q_case
#include "mmq.cuh"
DECL_MMQ_CASE(GGML_TYPE_PTQ1_0);
void dispatch_pack(ggml_backend_cuda_context &ctx,const mmq_args &args,cudaStream_t stream){
    ocs_mul_mat_q_case<GGML_TYPE_PTQ1_0,GGML_PREC_Q8>(ctx,args,stream);
}
''')
s=(cu/'mmq.cu').read_text()
at='        ggml_cuda_mul_mat_q_switch_type(ctx, args, stream, prec_src1);'
assert at in s
Path('mmq.cu').write_text(s.replace('#include "mmq.cuh"','''#include "ocs.cuh"
#include "mmq.cuh"
void dispatch_pack(ggml_backend_cuda_context &,const mmq_args &,cudaStream_t);''').replace(at,'''        if(!ids&&!gate_weight&&prec_src1==GGML_PREC_Q8)
            if(auto pp=packed_weights(src0,stream)){
                static int seen=0;
                if(++seen==1||seen%4096==0)fprintf(stderr,"AB MMQ stage=%s calls=%d\\n",getenv("PIPE_BEGIN"),seen);
                auto p=args;p.x=(const char*)pp;dispatch_pack(ctx,p,stream);return;
            }
'''+at,1))
s=(cu/'mmvq-ptq1_0.cuh').read_text()
a=s.index('    // qs[0..15]:')
b=s.index('\n',s.index('    fold(3); // elements 96..127 done'))
s=s[:a]+'''#pragma unroll
    for(int t=0;t<8;t++){
        int4 u[ncols];
#pragma unroll
        for(int j=0;j<ncols;j++)u[j]=*((const int4*)ycol[j]+t*nblk+kbx);
#pragma unroll
        for(int i=0;i<nrows;i++){
#pragma unroll
            for(int g=0;g<4;g++){
                uint32_t q=(bq[i]->w[(t%2)*4+g]>>(2*(t/2)))&0x03030303;
#pragma unroll
                for(int j=0;j<ncols;j++)sumi[j][i]=ggml_cuda_dp4a_us(q,int4_at(u[j],g),sumi[j][i]);
            }
        }
        if(t%2)fold(t/2);
    }'''+s[b:]
Path('vec.cuh').write_text(s.replace('block_ptq1_0','OcsBlock',5))
s=Path('trial/src/rows.cu').read_text().replace('#include "mmvq-ptq1_0.cuh"','#include "ocs.cuh"\n#include "vec.cuh"')
s=s.replace('    static bool first=true;', '''    auto pw=packed_weights(w,ctx.stream());
    if(!pw)return orig(ctx,w,x,ids,dst,fusion);
    static bool first=true;''').replace('2-row verifier','AB MMVQ').replace('<3,2>(w->data','<3,2>(pw')
Path('rows.cu').write_text(s)
