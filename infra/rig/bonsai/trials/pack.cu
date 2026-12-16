#include "common.cuh"
#include "ocs.cuh"
#include <mutex>
#include <map>
// One byte stores four trits in separate bit pairs. Each shift/mask
// gives a DP4A operand without division or the 5-trit tail shuffle.
__global__ void repack(const block_ptq1_0 *src,OcsBlock *dst,int blocks) {
    int tid=blockIdx.x*blockDim.x+threadIdx.x;
    int i=tid/8,lane=tid%8;
    if(i>=blocks)return;
    const uint8_t *b=(const uint8_t*)(src+i);
    uint32_t word=0;
    #pragma unroll
    for(int t=0;t<4;t++){
        #pragma unroll
        for(int a=0;a<4;a++){
            int u=(lane+8*t)*4+a;
            int j=u<80?u%16:u<120?16+(u-80)%8:24+(u-120)%2;
            int p=u<80?u/16:u<120?(u-80)/8:(u-120)/2;
            unsigned v=b[j];
            for(int k=0;k<p;k++)v=(3*v)&255;
            word|=((3*v)>>8)<<(8*a+2*t);
        }
    }
    dst[i].w[lane]=word;
    if(!lane)dst[i].d=src[i].d;
}
// Private, single-model, one-device-per-process experiment. Original
// matrices remain live for all unsupported shapes and graph capture.
const OcsBlock *packed_weights(const ggml_tensor *w,cudaStream_t stream){
    if(!(trial_mode()&1)||w->type!=GGML_TYPE_PTQ1_0||!ggml_is_matrix(w)||
       !ggml_is_contiguous(w)||!w->buffer||w->ne[0]%128||
       ggml_backend_buffer_get_usage(w->buffer)==GGML_BACKEND_BUFFER_USAGE_COMPUTE)return nullptr;
    static std::mutex mu;
    static std::map<const void*,OcsBlock*> cache;
    static size_t used=0,count=0;
    std::lock_guard<std::mutex> lock(mu);
    auto it=cache.find(w->data);
    if(it!=cache.end())return it->second;
    cudaStreamCaptureStatus cap;
    CUDA_CHECK(cudaStreamIsCapturing(stream,&cap));
    if(cap!=cudaStreamCaptureStatusNone)return nullptr;
    size_t blocks=ggml_nelements(w)/128,bytes=blocks*sizeof(OcsBlock),free,total;
    auto &p=cache[w->data];
    constexpr size_t mb=1<<20;
    if(used+bytes>896*mb)return nullptr;
    CUDA_CHECK(cudaMemGetInfo(&free,&total));
    if(free<bytes+1152*mb)return nullptr;
    if(cudaMalloc(&p,bytes)!=cudaSuccess){cudaGetLastError();p=nullptr;return nullptr;}
    repack<<<(blocks*8+255)/256,256,0,stream>>>((const block_ptq1_0*)w->data,p,blocks);
    CUDA_CHECK(cudaStreamSynchronize(stream));
    used+=bytes;
    if(++count==1||count%16==0||used>875*mb)
        fprintf(stderr,"AB PACK stage=%s matrices=%zu bytes=%zu\n",getenv("PIPE_BEGIN"),count,used);
    return p;
}
