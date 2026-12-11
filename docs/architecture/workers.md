---
status: current
last_verified: 2026-09-18
---

# Inference workers

Two `llama-server` processes on Rig 1, each pinned to its own GPU group. Configuration details: [configuration](../reference/configuration.md#workers-rig-etcocs-intelligenceworker-env). Units: [`infra/rig/`](../../infra/rig/).

## The split

| | Worker A | Worker B |
|---|---|---|
| Model | `inkling2-mini:26b` (UD-IQ4_XS, 15.7 GB) | `bonsai2.5:27b` (PTQ1_0 MTP) |
| GPUs | 4 cards | 1 card |
| Context | See [configuration](../reference/configuration.md#workers-rig-etcocs-intelligenceworker-env) | See [configuration](../reference/configuration.md#workers-rig-etcocs-intelligenceworker-env) |
| Port | `127.0.0.1:8081` | `127.0.0.1:8082` |
| Role | Reasoning model | Second model |

The table describes the deployment templates. The split started as 5 + 2 GPUs with a 0.5B model on Worker B and moved to 4 + 4 with Gemma in October. The Bonsai configuration uses one GPU from the old Worker B pool. See [status](../status.md) for the live configuration and [decision 0003](../decisions/0003-5-plus-2-gpu-split.md) for the initial split.

## Runtime: llama.cpp

- **Why llama.cpp:** it still supports Pascal GPUs and serves an OpenAI-style API ([decision 0001](../decisions/0001-llama-cpp-over-vllm.md)).
- **Pascal support is required.** The rig has CUDA 12.6; CUDA 13 dropped `sm_61` compilation support.
- **Build:** Worker A uses the upstream b13107 CUDA 12.8 package, which contains `sm_61` PTX and ran against the installed CUDA 12.6 libraries. Worker B uses the separate PrismML Pascal build for Bonsai's PTQ1_0 format. See [deploy the rig](../operations/deploy-rig.md#worker-bs-prismml-runtime).
- **Gotcha:** the old Qwen rollback binary has an absolute RUNPATH into `/opt/llama.cpp/src/build/bin`. Don't delete that build directory.
- **No NCCL in the former Qwen build.** Its multi-GPU performance was below baseline; this has not been established as the cause of Inkling performance.

## Flags that matter

| Flag | Why |
|---|---|
| `--split-mode layer --tensor-split …` (A) | Spreads layers across Worker A's GPUs |
| `--split-mode none` (B) | Keeps all Bonsai layers on Worker B's single visible GPU |
| `--n-gpu-layers 999` | Everything on the GPU |
| `--parallel`, `--cont-batching` | Slots per worker. The [gateway](./gateway.md) matches the count per lane. |
| `--flash-attn on` | **Must have a value** in this llama.cpp version. A bare `--flash-attn` swallowed `--metrics` as its value and crash-looped the service. |
| `--api-key ${WORKER_API_KEY}` | Only the orchestrator knows this secret |
| `--metrics --slots` | Prometheus metrics and slot inspection, for future monitoring |
| `--cache-ram 4096` (B) | Caps Worker B's saved prompts in host RAM. Worker A disables the prompt cache. The 8 GB default on both workers can exceed the rig's 16 GB, and the kernel's OOM killer stopped `llama-server` 8 times from 2026-10-20 to 2026-11-02 ([evidence](../../evidence/captures/2026-11-03-rig1-speed-tuning.md)) |
| `--spec-type ngram-mod …` (former Qwen A) | Previously used for copying and editing existing code; not enabled for Inkling ([evidence](../../evidence/captures/2026-11-03-rig1-speed-tuning.md)). |
| `UnsetEnvironment=GGML_CUDA_P2P` | Makes sure forced CUDA peer-to-peer isn't turned on. Some motherboard/IOMMU combinations fail or corrupt output with it. Only enable it after P2P tests pass for every GPU pair and a correctness soak passes ([original plan](../archive/inference-orchestrator-deployment-4plus3.md)). |

## Performance

Measured numbers: [deployment log](../../evidence/captures/2026-09-18-rig1-deployment-log.md#measured-performance-live-worker-direct) (worker-direct) and [e2e capture](../../evidence/captures/2026-09-17-public-api-e2e.md) (through the public API). The short version:

- **Worker B's historical measurements** are in the [November 3 Gemma capture](../../evidence/captures/2026-11-03-rig1-speed-tuning.md).
- **Worker A is slower than the baseline.** About 8.6–8.7 tok/s vs 12.5, even though it has fewer hops. A repeat measurement on 2026-11-03 gave the same 8.7 tok/s for free generation (8.3 at 7.8k prompt tokens), and 37.2 tok/s when copying text with speculative decoding on ([evidence](../../evidence/captures/2026-11-03-rig1-speed-tuning.md)). This is an **open issue**. The suspects are the missing NCCL and too few measurements ([status](../status.md#open-issue-worker-a-is-slower-than-baseline)). Research ideas from the deck (slide 20): speculative decoding, quantization levels, YaRN.

Both models can emit `reasoning_content` before the answer. That counts toward `max_tokens` ([API](../reference/api.md#models)).
