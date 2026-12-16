#include <dlfcn.h>
#include "ocs.cuh"
void ggml_cuda_flash_attn_ext(ggml_backend_cuda_context &ctx,ggml_tensor *dst) {
    auto q=dst->src[0],k=dst->src[1],v=dst->src[2],m=dst->src[3];
    auto ok=[](const ggml_tensor *t){return t->type==GGML_TYPE_Q4_0&&t->ne[0]==256&&t->ne[2]==4&&t->ne[3]==1&&t->nb[1]==576&&t->nb[2]==144;};
    int n=k->ne[1];
    float params[3];
    memcpy(params,dst->op_params,sizeof(params));
    if((trial_mode()&2)&&q->ne[1]==3&&n>=2048&&n<=26112){
        static int seen=0,active=0;
        if(!seen++)fprintf(stderr,"AB inspect stage=%s q=%ld,%ld,%ld k=%d mask=%ld,%ld,%ld,%d params=%g,%g,%g\n",
            getenv("PIPE_BEGIN"),q->ne[0],q->ne[1],q->ne[2],n,m?m->ne[0]:0,m?m->ne[1]:0,m?m->ne[2]:0,m?int(m->type):-1,params[0],params[1],params[2]);
        if(n==v->ne[1]&&ok(k)&&ok(v)&&q->ne[0]==256&&q->ne[2]==24&&q->ne[3]==1&&
           q->type==GGML_TYPE_F32&&q->nb[0]==4&&ggml_is_contiguous(dst)&&dst->type==GGML_TYPE_F32&&
           ggml_nelements(dst)==72*256&&m&&m->type==GGML_TYPE_F16&&m->ne[0]>=n&&m->ne[1]>=3&&
           m->ne[2]==1&&m->ne[3]==1&&m->nb[0]==2&&params[0]>0&&!params[1]&&!params[2]&&!dst->src[4]){
            int parts=(n+L-1)/L;
            ggml_cuda_pool_alloc<Part> scratch(ctx.pool());
            auto p=scratch.alloc(size_t(parts)*72);
            grouped<3><<<dim3(parts,4),256,0,ctx.stream()>>>(
                (const Block*)k->data,(const Block*)v->data,(const half*)m->data,(const float*)q->data,
                n,4,m->nb[1]/2,q->nb[1]/4,q->nb[2]/4,params[0],p);
            combine<<<72,D,0,ctx.stream()>>>(p,parts,(float*)dst->data);
            CUDA_CHECK(cudaGetLastError());
            if(++active==1||active%128==0)fprintf(stderr,"AB GQA stage=%s calls=%d n=%d\n",getenv("PIPE_BEGIN"),active,n);
            return;
        }
    }
    static auto orig=reinterpret_cast<decltype(&ggml_cuda_flash_attn_ext)>(dlsym(RTLD_NEXT,"_Z24ggml_cuda_flash_attn_extR25ggml_backend_cuda_contextP11ggml_tensor"));
    GGML_ASSERT(orig);orig(ctx,dst);
}
