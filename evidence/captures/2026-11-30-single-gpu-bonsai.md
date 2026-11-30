---
date: 2026-11-30
---

# Single-GPU Bonsai cutover

Verified over NetBird SSH on Rig 1 and EC2. Worker B serves `bonsai2.5:27b` with one GTX 1070 (GPU 4, UUID `GPU-2a70bbf9-ed03-162f-ddd5-c7ed42149d84`). Worker A retained PID 1700 across the cutover.

## Runtime and checkpoint

- Built PrismML `d7b28968306207fd176e7ff10796ccb6be607865` from source with GCC 13.3, CUDA 12.6, and `CMAKE_CUDA_ARCHITECTURES=61`. The runtime lives under `/opt/llama.cpp-prism/build/bin/`. Reproduce with [stage-bonsai.sh](../../infra/rig/stage-bonsai.sh).
- Verified the [publisher's GGUF](https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF/blob/main/Ternary-Bonsai-2.5-27B-PTQ1_0-mtp.gguf), 6,232,818,944 bytes, SHA-256 `e0fc5f3d47b9c926d52677d303b19df356a2376614b3e1cb9973865fc04ca431`.
- `--list-devices` reported only `CUDA0: NVIDIA GeForce GTX 1070` with the Worker B UUID pinned. `nvidia-smi --query-compute-apps=gpu_uuid,pid,used_gpu_memory --format=csv,noheader` mapped the live Bonsai PID 1191861 only to GPU 4 with 7,526 MiB allocated. GPUs 0, 2, and 6 had no compute process.
- Worker B reported `n_slots = 2, n_ctx_slot = 16384, kv_unified = 'false'`. Both `q8_0` KV caches fit. With `draft-mtp`, CUDA could not allocate a 244.29 MiB compute buffer at the same setting. The deployed service uses plain decoding on the MTP checkpoint.

## Live requests

The [API guide](../../docs/guides/using-the-api.md) has the request shape. The smoke prompt asked for `OCS CHECK OK` with temperature 0 and a 512-token budget. Bonsai used medium reasoning effort. The Rig 2 routing confirmation used `chat_template_kwargs.enable_thinking=false`.

| Check | Result |
|---|---|
| Direct Worker B blocking and streaming requests | Answer text returned and the stream ended with `[DONE]` |
| Two concurrent Worker B completions | Both completed on the one GPU with 769 and 1,019 input tokens |
| Rig orchestrator `GET /v1/models` | `bonsai2.5:27b`, `qwen3.8:27b` |
| Public `GET /v1/models` | `bonsai2.5:27b`, `qwen3.6:35b-a3b`, `qwen3.8:27b` |
| Public blocking and streaming Bonsai requests | Both returned answer text. The blocking check generated 39 tokens at about 15.3 tok/s |
| Public blocking requests for both Qwen IDs | Both returned answer text |
| Public request for `gemma4:26b` | HTTP 404, `model_not_found` |
| Public model list without a key | HTTP 401 |
| Open WebUI configured gateway feed | The stored connection retrieved the public list with one Bonsai ID. The model table held zero Gemma 4 entries |
| CLI prompt after Gemma removal | A loopback request through `curl` returned a Python palindrome checker |

## Retired files

After the public checks passed, `fuser` showed no users of either Gemma 4 GGUF. Both were removed and a filename scan of the model directory returned no Gemma matches. The files were `gemma-4-26B-A4B-it-UD-Q4_K_XL.gguf` and `gemma-4-12b-it-IQ4_XS.gguf`, totaling 23,386,714,656 bytes.
