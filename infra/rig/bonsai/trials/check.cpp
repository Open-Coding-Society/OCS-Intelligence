// One full verification step. Compare two GPU paths with independent FP64 softmax.
#include "ggml.h"
#include "ggml-alloc.h"
#include "ggml-backend.h"
#include "ggml-cuda.h"
#include <vector>
#include <random>
#include <cstdio>
#include <cmath>
#include <algorithm>
#include <cassert>
struct Block {uint16_t d;uint8_t q[16];};
static_assert(sizeof(Block)==18);
constexpr int N=25856,H=4,D=256;
double read(const Block *p,int i){
    return 0.25*(int((p[i/32].q[i%16]>>(i%32>=16?4:0))&15)-8);
}
int main(){
    std::mt19937 rng(42);
    std::vector<Block> K(N*H*8),V(N*H*8);
    for(auto *arr:{&K,&V})for(auto &b:*arr){
        b.d=0x3400; // FP16 0.25
        for(auto &x:b.q)x=rng()&255;
    }
    std::vector<float> Q(72*D),Y(72*D);
    std::normal_distribution<float> norm;
    for(auto &x:Q)x=norm(rng);
    std::vector<uint16_t> M(N*3,0xfc00);
    for(int s=0;s<3;s++)std::fill_n(M.begin()+N*s,25601+s,0);
    auto gpu=ggml_backend_cuda_init(0);
    auto ctx=ggml_init({2*1024*1024,nullptr,true});
    auto q=ggml_new_tensor_3d(ctx,GGML_TYPE_F32,D,24,3);
    auto k=ggml_new_tensor_3d(ctx,GGML_TYPE_Q4_0,D,H,N);
    auto v=ggml_new_tensor_3d(ctx,GGML_TYPE_Q4_0,D,H,N);
    auto mask=ggml_new_tensor_2d(ctx,GGML_TYPE_F16,N,3);
    auto perm=[&](ggml_tensor *a){return ggml_permute(ctx,a,0,2,1,3);};
    auto y=ggml_flash_attn_ext(ctx,perm(q),perm(k),perm(v),mask,0.0625f,0,0);
    auto graph=ggml_new_graph(ctx);
    ggml_build_forward_expand(graph,y);
    auto buf=ggml_backend_alloc_ctx_tensors(ctx,gpu);
    assert(buf);
    auto put=[](ggml_tensor *t,auto &a){assert(ggml_nbytes(t)==a.size()*sizeof(a[0]));ggml_backend_tensor_set(t,a.data(),0,ggml_nbytes(t));};
    put(q,Q);put(k,K);put(v,V);put(mask,M);
    assert(ggml_backend_graph_compute(gpu,graph)==GGML_STATUS_SUCCESS);
    ggml_backend_tensor_get(y,Y.data(),0,ggml_nbytes(y));
    ggml_backend_buffer_free(buf);
    ggml_free(ctx);
    ggml_backend_free(gpu);
    double worst=0,ss=0,rr=0;
    for(int j=0;j<72;j++){
        std::vector<double> z(25601+j/24);
        for(int t=0;t<(int)z.size();t++){
            auto p=&K[(t*H+j%24/6)*8];
            for(int d=0;d<D;d++)z[t]+=Q[D*j+d]*read(p,d)/16;
        }
        double m=*std::max_element(z.begin(),z.end()),den=0,sum[D]={};
        for(int t=0;t<(int)z.size();t++){
            double a=exp(z[t]-m);
            den+=a;
            auto p=&V[(t*H+j%24/6)*8];
            for(int d=0;d<D;d++)sum[d]+=a*read(p,d);
        }
        for(int d=0;d<D;d++){
            double ref=sum[d]/den,delta=Y[j*D+d]-ref;
            assert(std::isfinite(delta));
            worst=std::max(worst,fabs(delta));ss+=delta*delta;rr+=ref*ref;
        }
    }
    printf("max_abs=%.9g relative_L2=%.9g\n",worst,sqrt(ss/rr));
}
