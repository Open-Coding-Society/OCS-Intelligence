#!/bin/bash
# Mirror of /root/start.sh inside the inferssd-systemd container on Rig 2 (checked 2026-12-04).
# /root/.local/bin/inferssd selects the native InferSSD build and the GTX 1080 Ti.

model=/root/.local/share/inferssd/models/bartowski--Qwen3.8-Flash-Next-GGUF/Qwen3.8-Flash-Next-IQ4_XS/Qwen3.8-Flash-Next-IQ4_XS-00001-of-00003.gguf
export LLAMA_ARG_FLASH_ATTN=${LLAMA_ARG_FLASH_ATTN:-on}
export LLAMA_ARG_CACHE_TYPE_K=${LLAMA_ARG_CACHE_TYPE_K:-q8_0}
export LLAMA_ARG_CACHE_TYPE_V=${LLAMA_ARG_CACHE_TYPE_V:-q8_0}
export LLAMA_ARG_SPEC_TYPE=${LLAMA_ARG_SPEC_TYPE:-none}

exec /root/.local/bin/inferssd cli -m "$model" --context 12288 \
  --set host.headroom_mib=1024 --set prefetch.depth=64 "$@"
