---
status: current
last_verified: 2026-11-30
---

# API reference

The public API is an OpenAI-compatible subset. For examples, see [using the API](../guides/using-the-api.md). For live model routing and response checks, see the [Bonsai cutover](../../evidence/captures/2026-11-30-single-gpu-bonsai.md).

**Base URL:** `https://ai.opencodingsociety.com/v1`
Send `Authorization: Bearer <OCS_API_KEY>` on model catalog and completion requests. For key setup, see [Using the API](../guides/using-the-api.md).

## Endpoints

| Method | Path | Auth | Uses a GPU slot | Notes |
|---|---|---|---|---|
| `GET` | `/healthz` | no | no | Gateway liveness: `{"status":"ok"}`. Doesn't check the rig. |
| `GET` | `/v1/models` | yes | no | Lists the aliases configured in LiteLLM. Skips the wait line. |
| `POST` | `/v1/chat/completions` | yes | yes | Blocking or `"stream": true` (SSE). Goes through the [wait line](../architecture/gateway.md). |
| `GET` | `/` and everything else | Open WebUI login | — | Open WebUI (browser chat). `/api/version` returns its version. OCS model requests go through LiteLLM and the admission gateway. |

Anything else OpenAI offers (embeddings, completions, images, tools, …) isn't implemented.

## Models

The table reflects the deployment templates. See [status](../status.md) for which versions are live.

| `model` | Worker | Context | Notes |
|---|---|---:|---|
| `inkling2-mini:26b` | A (Rig 1) | 32768 | Inkling 2 Mini UD-IQ4_XS. It can emit `reasoning_content` before `content`; leave enough output tokens for the answer. |
| `bonsai2.5:27b` | B (Rig 1) | 81920 | Ternary Bonsai 2.5 27B, text only. It can emit `reasoning_content` before `content`. |
| `qwen3.6:35b-a3b` | Rig 2 | 524288, shared by 2 slots | Mixture-of-experts model on all 9 GPUs of Rig 2. |
| `qwen3.5:4b` | Mac minis #1-#30 | 8192 per node | Qwen3.5-4B Q4_K_M on CPUs, one request per node, up to 30 at once ([0019](../decisions/0019-mac-mini-model-in-the-public-api.md)). About 5 tok/s per answer, ~12 tok/s prompt processing, so keep prompts short. Thinking is off. |

Worker A’s context is set by its systemd drop-in; other contexts come from `CONTEXT_SIZE` in the [worker env](./configuration.md#workers-rig-etcocs-intelligenceworker-env). Worker B uses its full context for one request at a time. For Rig 2, see [switching the model](../operations/deploy-rig.md#switching-rig-2s-model).

## Responses and errors

| HTTP | When | Body / headers | Raised by |
|---|---|---|---|
| 200 | Success | OpenAI `chat.completion` or `chat.completion.chunk` | worker and key service |
| 401 or 403 | Missing, invalid, or blocked Bearer key | Rejected before queueing | key service |
| 400 or 404 | Unknown model | LiteLLM rejects unknown aliases with 400. The admission gateway returns 404 if it has no lane for a configured model. | key service or gateway |
| 429 | Wait line for that model is full | `Retry-After: 15` | gateway |
| 429 | Orchestrator's own cap (`QUEUE_CAPACITY_PER_WORKER`) hit | same body, `Retry-After: 5` | orchestrator (only reachable if someone bypasses the gateway) |
| 499 | Blocking client disconnected while waiting | empty | gateway |
| 502 | Gateway couldn't reach the orchestrator | `{"detail":"Upstream communication failed"}` | gateway |
| 503 | Worker for that model is unhealthy | `error.code = "worker_unavailable"` | orchestrator |

If an upstream error happens **mid-stream**, the error arrives as an SSE event (`data: {"error": {...}}`) followed by `data: [DONE]`, because the HTTP status has already been sent.

## Streaming details

- Content type `text/event-stream`. Chunks follow OpenAI's format and end with `data: [DONE]`.
- The edge sends SSE keepalive comments about every 15 s while a stream is quiet. OpenAI clients ignore comments.
- For `inkling2-mini:26b`, `delta.reasoning_content` chunks come before `delta.content` chunks.
- Closing the connection leaves the line, or frees the GPU slot if you already had it.

## Rig-internal endpoints (not public)

The orchestrator on `:9000` also serves `/healthz`, `/readyz` (200 if at least one worker is healthy, otherwise 503), `/v1/models`, and `/v1/chat/completions`. Workers serve llama.cpp's `/health`, `/metrics`, and `/slots` on localhost. Ports are in [hosts](./hosts.md).
