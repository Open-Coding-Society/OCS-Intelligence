---
date: 2026-12-16
---

# First LLM benchmark on the Mac mini cluster: Qwen3.5-4B on all 30 workers

The overnight job ran on #0 on 2026-12-15 from 10:45 to 12:09. A corrected load test followed on 2026-12-16. Raw files are on #0 in `~ocs/bench-2026-12-15/`.

## Setup

- **Model:** `unsloth/Qwen3.5-4B-GGUF`, `Qwen3.5-4B-Q4_K_M.gguf`. It is 2.74 GB on disk (llama.cpp reports 2.54 GiB and 4.21 B parameters). Its sha256 matched Hugging Face's.
- **Download and copy:** downloaded once to silver (#25), at about 4 MB/s on the school uplink. Copied to #1-#30 over the switch, 30 of 30 verified in 13 min.
- **llama.cpp:** b13335 (`1.1.1-dev`, commit `c873d177e`), the prebuilt CPU release. It loaded `libggml-cpu-haswell.so` (tag `llama` in the playbook).
- **Server:** `llama-server` on each worker's wired address, port 8080, `-t 2 -np 4 -c 16384`, with an API key. It ran outside Ray while the cluster was idle.
- **Load:** generated from #0 (`loadtest.py`), using the chat API with thinking off.
  - The prompt is a short code-review request of about 70 tokens.
  - Completions are capped at 128 tokens for 1 client per node and 256 for the rest.

## One node (#1)

`llama-bench`, 3 repetitions:

| Threads | Prompt (pp512) | Generation (tg128) |
|---|---|---|
| 2 | 13.9 ± 1.3 tok/s | 4.60 ± 0.08 tok/s |
| 4 | 12.7 ± 0.1 tok/s | 4.48 ± 0.03 tok/s |

`llama-batched-bench` (prompt 256, generate 128, 2 threads; 4 threads was within 2%):

| Parallel sequences | Prompt tok/s | Generation tok/s (all sequences) |
|---|---|---|
| 1 | 13.0 | 4.43 |
| 2 | 12.4 | 4.79 |
| 4 | 12.4 | 5.75 |
| 8 | 12.5 | 5.16 |

- **Hyperthreads don't help.** 2 threads is as fast as 4, or slightly faster.
- **Prompt processing is compute-bound at about 13 tok/s.** That's about 110 GFLOP/s at 8.4 GFLOP per token, close to the 145 GFLOP/s matmul peak measured on 2026-12-15. A 1,000-token prompt takes about 75 s before the first output token.
- **Generation is about 4.5 tok/s for one stream and peaks around 5.75 tok/s at 4 parallel streams.** Batching adds little, so generation is mostly compute-bound here, not memory-bound. 4.6 tok/s × 2.54 GiB is only about 12.5 GB/s of weight reads.

## The whole cluster (30 workers)

| Clients per node | Cluster tok/s generated | Per-stream tok/s (median) | Median request latency | Errors |
|---|---|---|---|---|
| 1 (2026-12-15) | **129** | 5.1 | about 24 s for 128 tokens | 0 |
| 4, corrected (2026-12-16, 180 s) | **152** | 1.7 | 76-89 s for 256 tokens | 0 |

- **The first run's 4- and 8-client results and its soak are invalid as cluster totals.** aiohttp's default cap of 100 connections left most of the 120 or 240 clients queued, and those queued clients were the ones for #26-#30. #26-#30 stayed at 44 °C and full clock speed, and they finished almost nothing in the soak (16 time-outs). The 1-client run (30 connections) was unaffected. The rerun with no cap had all 30 nodes completing requests, with 0 errors.
- **Capacity:** about 150-190 tok/s of generation across the cluster. That is about 5-6.5 tok/s per node, depending on temperature.

## Thermals (logged every minute, 20-minute soak at 4 clients per node)

- 780 samples, mean 77 °C, maximum 100 °C (package temperature).
- **Hot half (15 nodes):** #1, #2, #4, #5, #8, #10, #11, #12, #14, #16, #18, #19, #21, #23, #25.
  - Peaks of 95-100 °C, clocks down to 1.5-2.1 GHz, averaging 2.3-2.65 GHz.
  - Each produced 4.8-5.6 tok/s.
- **Cool half (10 nodes):** #3, #6, #7, #9, #13, #15, #17, #20, #22, #24.
  - Peaks of 77-92 °C, holding about 2.8 GHz.
  - Each produced 6.3-6.5 tok/s, about 20% more.
- **#26-#30 weren't loaded in the soak** (see above), so they have no thermal data.
- **Fans during the 2026-12-16 rerun:**

  | Node | Fan (max 4,800 RPM) | Package temp |
  |---|---|---|
  | #4 (hot) | 4,798 RPM | 96 °C |
  | #8 (hot) | 4,801 RPM | 99 °C |
  | #13 (cool) | 4,307 RPM | 75 °C |
  | #7 (cool) | 4,317 RPM | 75 °C |

  `mbpfan` is active on all four. The hot nodes are at full fan speed and still at the limit, so the cause is airflow (placement, blocked intake) or aged thermal paste, not fan control.

## Quality sample

The prompt was "Explain what a Python list comprehension is, with one short example" (thinking off, on #1). The model answered correctly and cleanly with a `[x**2 for x in range(5)]` example. Prompt: 26 tokens at 9.7 tok/s; 128 tokens generated at 5.1 tok/s.

## For comparison

Rig 1's Worker A runs the dense Qwen3.8-27B on 4 GTX 1070s. It generates 8.7 tok/s per stream and processes prompts at 193-335 tok/s ([2026-11-03](./2026-11-03-rig1-speed-tuning.md)). One Mac mini runs a model a seventh that size at about half the generation speed. Its prompt processing is 15-25× slower.
