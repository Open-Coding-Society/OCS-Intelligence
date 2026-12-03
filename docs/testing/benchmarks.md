---
status: current
last_verified: 2026-10-23
---

# Benchmarks

How to measure speed on the live API and plot the speed vs intelligence chart. Code: [`benchmark/`](../../benchmark/). Checked against the code on 2026-10-23.

## Run it

```bash
uv sync                                                            # once; the dev group includes benchmark/requirements.txt
uv run python -m benchmark run --out benchmark/results/latest.json        # needs .env
uv run python -m benchmark plot --results benchmark/results/latest.json --out benchmark/results/pareto.png
```

Options for `run`: `--repeats N` (default 5), `--max-output-tokens N`, `--models bonsai2.5:27b qwen3.8:27b`.

`benchmark/results/` is gitignored. **To keep a run, copy the JSON and PNG into `evidence/benchmarks/YYYY-MM-DD-…`** and add a line to the [evidence log](../../evidence/evidence.md).

## What it measures

Streaming metrics based on the Artificial Analysis performance methodology ([`metrics.py`](../../benchmark/metrics.py)):

| Metric | Definition |
|---|---|
| Time to first token | From sending the request to the first reasoning **or** answer text |
| Time to first answer token | From sending the request to the first `content` text (after any reasoning) |
| Output speed | o200k_base tokens received after the first chunk ÷ time from that chunk to the last |
| Mean inter-token latency | 1 ÷ output speed |
| Inter-chunk latency p50 / p95 | Gaps between SSE chunks |
| Native speed | llama.cpp's own `predicted_per_second`, for comparison |

The requests go through the public API. A sample that got a gateway `: queued` comment is flagged `includes_queue`. It stays in the raw repeats but is **left out of the aggregates** (counted as `excluded_queue`). Benchmark when the class isn't using the service, or most samples will be excluded.

When the EC2 key service is in the path, its `: ping` keepalives indicate stream silence. They do not distinguish a queued request from model prefill. Public latency measurements can include queue time on that deployment.

## Workloads

Prompts of 1k, 10k, and 100k input tokens (o200k_base), built from original filler text ([`workloads.py`](../../benchmark/workloads.py)). The benchmark skips workloads when input + `max_tokens` exceeds the context set in [`models.py`](../../benchmark/models.py). Bonsai's single-GPU context skips the 100k workload.

## The chart

X is median output speed measured on our rig (1k input). Y is the **published** Artificial Analysis Intelligence Index for Qwen3.8 27B (score 28, published 2026-09-22). That score comes from their API evaluation. Bonsai's speed appears on the x-axis because [`models.py`](../../benchmark/models.py) has no pinned intelligence score for it.

## Other speed tools

`llama-bench` is installed on the rig (`/opt/llama.cpp/bin/`). It measures raw decode speed without the network or queue, and it's the planned next step for [Worker A's slowness](../architecture/workers.md#performance).
