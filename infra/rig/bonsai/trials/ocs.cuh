#pragma once
#include <stdint.h>
#include <sys/mman.h>
#include <fcntl.h>
#include <unistd.h>
#include <cstdlib>
#include <cstdio>
struct OcsBlock { uint32_t w[8]; float d; };
static_assert(sizeof(OcsBlock)==36);
static inline int trial_mode() {
    static const volatile char *p=[]() -> const volatile char * {
        const char *path=getenv("BENCH_FLAG");
        if(!path)return nullptr;
        int fd=open(path,O_RDONLY|O_CLOEXEC);
        if(fd<0)return nullptr;
        void *data=mmap(nullptr,1,PROT_READ,MAP_SHARED,fd,0);
        close(fd);
        return data==MAP_FAILED?nullptr:(const volatile char*)data;
    }();
    int m=p?*p-'0':0;
    return m>=0&&m<=3?m:0;
}
struct ggml_tensor;
const OcsBlock *packed_weights(const ggml_tensor *,cudaStream_t);
