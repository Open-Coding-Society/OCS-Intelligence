// Self-contained Pascal path for a chunked Q4_0 + log-mass cache.
// Layout K,V=[physical rows, KV heads, 8 x 18B]. Q,out=[step, Q heads, 256].
// Post-RoPE prefix rows first. The tail includes the current 1–3 tokens.
// Separate softmax partitions avoid materializing a dequantized GPU mirror.
#include <cuda_runtime.h>
#include <cuda_fp16.h>
#include <cmath>
#include <cstdint>
namespace {
struct Block { half d; uint8_t q[16]; };
static_assert(sizeof(Block)==18,"ggml q4_0");
constexpr int W=32, D=256, L=128, G=6;
struct Part { float x[D], m, z; };
__device__ float read4(const Block &b,int lane) {
    return __half2float(b.d)*(float(((b.q[lane&15]>>(lane&16?4:0))&15))-8.f);
}
template<bool Max> __device__ float reduce(float x) {
    #pragma unroll
    for(int b=16;b;b/=2) {
        float y=__shfl_xor_sync(0xffffffff,x,b);
        x=Max?fmaxf(x,y):x+y;
    }
    return x;
}
// One CTA shares every K and V vector across all six GQA heads and
// the speculative rows, with 8 lanes per 256-dimensional dot product.
template<int Steps>
__global__ void grouped(const Block *k,const Block *v,const float *bias,const float *q,
                        int n,int h,int prefix,float scale,Part *out) {
    constexpr int C=G*Steps;
    __shared__ float Q[C][8][33];
    __shared__ float weights[C][L+1];
    int d=threadIdx.x, head=blockIdx.y, base=blockIdx.x*L;
    int lane=d%32, warp=d/32, sub=d%8;
    #pragma unroll
    for(int col=0;col<C;col++){
        int j=(col/G*h+head)*G+col%G;
        Q[col][d/32][lane]=q[j*D+d];
    }
    __syncthreads();
    #pragma unroll 1
    for(int r=d/8;r<L;r+=32) {
        int row=(base+r)*h+head;
        float dot[C]={};
        if(base+r<n) {
            Block kb=k[row*8+sub];
            #pragma unroll 2
            for(int a=0;a<32;a++) {
                float f=read4(kb,a);
                #pragma unroll
                for(int col=0;col<C;col++) dot[col]=fmaf(f,Q[col][sub][a],dot[col]);
            }
        }
        float beta=base+r<prefix?bias[row]:0.f;
        #pragma unroll
        for(int col=0;col<C;col++) {
            float sum=dot[col];
            #pragma unroll
            for(int b=4;b;b/=2)sum+=__shfl_xor_sync(0xffffffff,sum,b);
            if(!sub)weights[col][r]=base+r<n-Steps+1+col/G?sum*scale+beta:-INFINITY;
        }
    }
    __syncthreads();
    for(int col=warp;col<C;col+=8){
        float m=-INFINITY;
        #pragma unroll
        for(int a=lane;a<L;a+=32)m=fmaxf(m,weights[col][a]);
        m=reduce<true>(m);
        float z=0;
        #pragma unroll
        for(int a=lane;a<L;a+=32) {
            float w=isfinite(m)?__expf(weights[col][a]-m):0.f;
            weights[col][a]=w;
            z+=w;
        }
        z=reduce<false>(z);
        if(!lane){
            int j=(col/G*h+head)*G+col%G;
            auto &p=out[j*gridDim.x+blockIdx.x]; p.m=m;p.z=z;
        }
    }
    __syncthreads();
    float acc[C]={};
    #pragma unroll 4
    for(int a=0;a<min(L,n-base);a++){
        float x=read4(v[((base+a)*h+head)*8+warp],lane);
        #pragma unroll
        for(int col=0;col<C;col++)acc[col]=fmaf(x,weights[col][a],acc[col]);
    }
    #pragma unroll
    for(int col=0;col<C;col++) {
        int j=(col/G*h+head)*G+col%G;
        out[j*gridDim.x+blockIdx.x].x[d]=acc[col];
    }
}
// A warp evaluates a query against one partition. All rows here already
// have absolute rotary positions, including keys selected from older chunks.
__global__ void attend(const Block *k,const Block *v,const float *bias,const float *q,
                        int n,int h,int prefix,int steps,float scale,Part *out) {
    int lane=threadIdx.x, wr=threadIdx.y;
    int j=blockIdx.y*blockDim.y+wr;
    if(j>=h*G*steps)return;
    int head=(j/G)%h, t=j/(h*G), start=blockIdx.x*L;
    int stop=min(start+L,n-steps+1+t);
    float query[8],acc[8]={},z=0.f,m=-INFINITY;
    #pragma unroll
    for(int a=0;a<8;++a) query[a]=q[j*D+32*a+lane];
    for(int r=start;r<stop;r++) {
        int row=r*h+head;
        float val=0;
        #pragma unroll
        for(int a=0;a<8;++a)val=fmaf(query[a],read4(k[row*8+a],lane),val);
        float score=reduce<false>(val)*scale+(r<prefix?bias[row]:0.f);
        float mx=fmaxf(m,score);
        float alpha=__expf(m-mx), w=__expf(score-mx);
        #pragma unroll
        for(int a=0;a<8;++a)acc[a]=fmaf(read4(v[row*8+a],lane),w,acc[a]*alpha);
        z=fmaf(z,alpha,w);
        m=mx;
    }
    Part &p=out[j*gridDim.x+blockIdx.x];
    #pragma unroll
    for(int a=0;a<8;++a)p.x[32*a+lane]=acc[a];
    if(lane==0){p.m=m;p.z=z;}
}
__global__ void combine(const Part *parts,int n,float *out) {
    int row=blockIdx.x, d=threadIdx.x;
    const Part *p=parts+row*n;
    float m=-INFINITY;
    for(int i=d%32;i<n;i+=32)m=fmaxf(m,p[i].m);
    m=reduce<true>(m);
    float z=0,y=0;
    for(int i=0;i<n;i++){
        float w=__expf(p[i].m-m);
        y=fmaf(p[i].x[d],w,y);
        z=fmaf(p[i].z,w,z);
    }
    out[row*D+d]=y/z;
}
}
extern "C" size_t workspace(int n,int h,int steps) {
    return size_t((n+L-1)/L)*h*G*steps*sizeof(Part);
}
extern "C" int match_decode(const void *k,const void *v,const float *bias,const float *q,
        int n,int h,int prefix,int steps,float scale,void *scratch,float *out,cudaStream_t stream) {
    if(prefix<0||n<prefix+steps||h<=0||steps<1||steps>3||!scratch||!out||!k||!v||!q||
       (prefix&&!bias)||!(scale>0))return int(cudaErrorInvalidValue);
    int parts=(n+L-1)/L, rows=h*G*steps;
    if(steps==3) grouped<3><<<dim3(parts,h),256,0,stream>>>(
        (const Block*)k,(const Block*)v,bias,q,n,h,prefix,scale,(Part*)scratch);
    else attend<<<dim3(parts,(rows+5)/6),dim3(W,6),0,stream>>>(
        (const Block*)k,(const Block*)v,bias,q,n,h,prefix,steps,scale,(Part*)scratch);
    auto status=cudaGetLastError();
    if(status!=cudaSuccess)return int(status);
    combine<<<rows,D,0,stream>>>((const Part*)scratch,parts,out);
    return int(cudaGetLastError());
}
