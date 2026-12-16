---
date: 2026-12-15
---

# Bonsai prefill microbatch comparison

The [microbenchmark](../../infra/rig/bonsai/rowsbench.py) ran the deployed 128-token tile on GPU 6 when the service was idle. It uses the rig's check-matmul.cpp with the row count read from ROWS, 13 repetitions and the first three excluded. Each 512-row control is the mean of the two bracketing medians. Timing is milliseconds normalized to 512 input rows. The first 256 output rows matched byte for byte for every width.

| Projection | 256 | 512 | 1,024 |
|---|---:|---:|---:|
| Up | 7.553 | 7.381 | 7.277 |
| Down | 8.297 | 7.591 | 7.601 |
| QKV | 4.432 | 4.426 | 4.318 |

This isolates matrix multiplication and excludes transfer, attention and pipeline latency. The largest improvement was around 2.4%. The live setting remains 512.
