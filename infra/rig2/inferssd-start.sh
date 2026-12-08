#!/bin/bash
# Copied to /root/start.sh inside the inferssd-systemd container on Rig 2.
# Docker publishes port 8080 on the Rig 2 host's loopback address.

model=/root/.local/share/inferssd/models/bartowski--Qwen3.8-Flash-Next-GGUF/Qwen3.8-Flash-Next-IQ4_XS/Qwen3.8-Flash-Next-IQ4_XS-00001-of-00003.gguf
export LLAMA_ARG_FLASH_ATTN=${LLAMA_ARG_FLASH_ATTN:-on}
export LLAMA_ARG_CACHE_TYPE_K=${LLAMA_ARG_CACHE_TYPE_K:-q8_0}
export LLAMA_ARG_CACHE_TYPE_V=${LLAMA_ARG_CACHE_TYPE_V:-q8_0}
export LLAMA_ARG_SPEC_TYPE=${LLAMA_ARG_SPEC_TYPE:-none}
# Keep coding replies visible by default. Requests can opt into reasoning.
export LLAMA_ARG_REASONING=${LLAMA_ARG_REASONING:-off}

exec "${INFERSSD_BIN:-/root/.local/bin/inferssd}" serve -m "$model" \
  --host 0.0.0.0 --port 8080 --context 12288 \
  --set "host.headroom_mib=${INFERSSD_HOST_HEADROOM_MIB:-1024}" \
  --set prefetch.depth=64 "$@"
