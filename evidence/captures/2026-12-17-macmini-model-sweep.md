---
date: 2026-12-17
---

# Mac mini cluster: eight models, speed and coding quality (overnight 2026-12-16/17)

The jobs ran on #0 (`~ocs/jobs-2026-12-16/`) on Mac minis #1-#30, with llama.cpp b13335. The solutions were scored afterwards on an operator laptop, never on the cluster. It follows [the first benchmark](./2026-12-16-macmini-qwen35-4b-benchmark.md).

## Method

- **Problems:** every model answered the 164 HumanEval+ problems and the 378 MBPP+ problems (evalplus `v0.1.10` / `v0.2.0` data).
- **Prompting:** evalplus's instruct prompt ("a self-contained Python script ... in a markdown code block"), temperature 0, up to 768 output tokens, thinking off.
- **Exceptions:** Qwen3.8-27B ran HumanEval+ only, because it is slow. Flash-Next got through 59 of the 164 HumanEval+ problems in its 3-hour slot.
- **Servers:** `llama-server` under `systemd-run` with `MemoryMax` and no swap, 2 slots, `-c 8192`, loaded into RAM with `-lm dio`.
- **Pairs:** the larger models ran on 2-node RPC pairs (a host plus a `ggml-rpc-server` partner, half the layers each).
- **Scoring:** `evalplus 0.3.1` in a bubblewrap sandbox: no network, no home directory, only the scoring venv, the problem data and the samples folder. Code was extracted with evalplus's own `sanitize`.
  - "HE+" and "MBPP+" are base plus extra tests: the stricter number.
  - Missing problems count as failures in evalplus's own pass@1. The table gives pass rates over the problems attempted.

## Results

| Model (GGUF) | Setup | Gen tok/s per stream* | Prompt tok/s per stream* | Cluster tok/s | Median answer (tokens) | HumanEval+ | MBPP+ |
|---|---|---|---|---|---|---|---|
| Qwen3.5-2B Q4_0 | 30 nodes | 5.7 | 27.5 | 277 | 233 | 50.6% | 42.3% |
| LFM2.5-8B-A1B Q4_0 | 30 nodes | 7.1 | 20.5 | 358 | 723 | 40.9% | 50.3% |
| Gemma 4 E2B QAT Q4_0 | 30 nodes | 5.2 | 51.1 | 267 | 620 | 70.1% | 53.7% |
| Qwen3.5-4B Q4_K_M | 30 nodes | 2.5 | 11.8 | 118 | 216 | 78.0% | 63.5% |
| Gemma 4 26B-A4B UD-IQ4_NL | 15 pairs | 1.6 | 7.9 | 45 | 356 | 92.7% | 75.7% |
| Qwen3.6-35B-A3B UD-IQ4_NL | 15 pairs | 1.9 | 7.8 | 43.5 (24-min soak) | 148 | 89.0% | 77.2% |
| Qwen3.8-27B UD-Q4_K_M (dense) | 15 pairs | 0.4 | 2.0 | 9.2 | 216 | 90.2% | not run |
| Qwen3.8-Flash-Next UD-IQ4_XS | silver + 8 RPC | 1.7 | 3.6 | 1.2 | 157 | 96.6% (59 attempted) | not run |

\* Medians of each request's own `timings`, with **2 requests per server running at once**. A single stream alone is faster: the 35B-A3B pair ran a lone stream at 3.65 tok/s on 2026-12-16 (pair test, #13 + #7), and the 2B at 11.6 tok/s ([tuning matrix](../pending-playbook.md)).

Base-test pass rates (without the extra tests), for reference:

| Model | HumanEval | MBPP |
|---|---|---|
| Qwen3.5-2B | 56.1% | 52.9% |
| LFM2.5-8B-A1B | 43.3% | 57.7% |
| Gemma 4 E2B | 73.8% | 65.1% |
| Qwen3.5-4B | 81.7% | 78.0% |
| Gemma 4 26B-A4B | 95.7% | 88.1% |
| Qwen3.6-35B-A3B | 92.1% | 92.1% |
| Qwen3.8-27B | 94.5% | not run |
| Flash-Next (59 attempted) | 98.3% | not run |

## Correct HumanEval+ solutions per hour, whole cluster

This is cluster tok/s × 3600 ÷ median answer length × HE+ pass rate. It's a rough measure of useful work.

| Model | Correct solutions per hour |
|---|---|
| Qwen3.5-2B | about 2,170 |
| Qwen3.5-4B | about 1,530 |
| Gemma 4 E2B | about 1,090 |
| Qwen3.6-35B-A3B | about 940 |
| LFM2.5-8B-A1B | about 730 |
| Gemma 4 26B-A4B | about 420 |
| Qwen3.8-27B | about 140 |
| Flash-Next | about 27 |

## Notes and caveats

- **The two mixture-of-experts pairs match the dense 27B's quality at about 5× its throughput.** Gemma 4 26B-A4B scored 92.7% HE+ and Qwen3.6-35B-A3B 89.0%, against 90.2% for the 27B. They are the quality options for this cluster.
- **Flash-Next scored highest but is not practical here.** It reached 96.6% on the 59 problems it attempted, which were the first 59 HumanEval problems and may be easier than the rest.
  - It took 42 minutes to load: silver read 94 GB from its 5,400 RPM disk through a 13 GB memory cap.
  - It then ran at 1.2 tok/s, because its 28.8 GB engram table is read from silver's disk on every token.
- **LFM2.5-8B-A1B is the fastest, but rambles.** Its median answer is 723 tokens against a cap of 768, so many answers were probably cut off. Its scores understate the model.
- **The first 35B-A3B run was OOM-killed.** Every pair host hit the 13.5 GB cap, because llama-server keeps an 8 GB prompt cache and 32 context checkpoints per slot by default. With `--cache-ram 0 -ctxcp 2` the rerun and the 24-minute soak had 0 errors ([log](../pending-playbook.md)).
- **No thermal correction:** pairs and single nodes ran on mixed hot and cool nodes. Rack airflow is still unfixed.
