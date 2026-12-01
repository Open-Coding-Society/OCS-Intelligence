---
date: 2026-11-30
---

# Bonsai context expansion

Verified on Rig 1 and EC2 over NetBird SSH. The prior configuration used two 16,384-token slots with a `q8_0` KV cache. Copilot's Agent prompt builder could exhaust its smaller input budget while adding tool definitions and internal instructions. [VS Code issue #325197](https://github.com/microsoft/vscode/issues/325197)

## Trials on GPU 4

All trials used the same Bonsai PTQ1_0 checkpoint and PrismML runtime. One slot received the total context and used `q4_0` for both KV caches.

| Context | Microbatch | Result |
|---:|---:|---|
| 65,536 | 512 | Loaded with 833 MiB free |
| 98,304 | 512 | Loaded with 97 MiB free |
| 98,304 | 256 | Loaded with 195 MiB free. The first completion failed with CUDA out of memory in `cuMemCreate` |
| 81,920 | 256 | Short completion and long public stream passed. GPU monitoring sampled 205 MiB free during the long request |

## Deployed profile

- Worker B uses one slot with 81,920 tokens, Flash Attention, and `--ubatch-size 256`. `/slots` reported `[(0, False, 81920)]` when idle. `nvidia-smi --query-compute-apps=gpu_uuid,pid,used_gpu_memory --format=csv,noheader` mapped the worker PID only to GPU 4.
- EC2 uses `GROUP_B_INFLIGHT=1`. Rig 1's orchestrator worker HTTP read timeout is 3,600 seconds to allow longer prefill.
- The [Copilot sample](../../docs/guides/copilot-chat-endpoint.json) gives Bonsai 77,824 input tokens and 4,096 output tokens.

## Public long-context check

Sent a streamed `POST /v1/chat/completions` for `bonsai2.5:27b` with temperature 0, medium reasoning effort, a 256-token output budget, and usage reporting enabled. The prompt placed a code word before 20,480 repetitions of ` sample` and requested the word at the end.

The stream returned HTTP 200, recovered the code word, and ended with `[DONE]`. The API counted 20,512 prompt tokens and 87 output tokens. Prefill took 276.98 seconds at 74.06 tokens/s. The worker recorded zero restarts on the deployed profile. The public list returned Bonsai and both Qwen IDs.

A separate public request with `tool_choice: "required"` returned the expected structured function call.
