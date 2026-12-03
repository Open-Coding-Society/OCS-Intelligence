#!/bin/bash
# Mirror of /root/start.sh inside the inferssd-systemd container on Rig 2 (checked 2026-12-03).
# /root/.local/bin/inferssd wraps inferssd 0.1.5 with:
#   INFERSSD_HOME=/root/.local/share/inferssd
#   CUDA_VISIBLE_DEVICES=GPU-51bb095a-33b3-54e1-8673-58f98f275bc0 (GPU 0, GTX 1080 Ti)

model=/root/.local/share/inferssd/models/bartowski--Qwen3.8-Flash-Next-GGUF/Qwen3.8-Flash-Next-IQ4_XS/Qwen3.8-Flash-Next-IQ4_XS-00001-of-00003.gguf
exec /root/.local/bin/inferssd cli -m "$model" --context 8192 "$@"
