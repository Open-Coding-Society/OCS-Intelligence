---
date: 2026-12-15
---

# Rig 1 Service B kernel comparison

On December 15, the isolated Service B worker ran one cold prompt per configuration on GPUs 6, 2 and 0. Each request evaluated the same 25,600 input IDs with zero cache hits and generated 128 greedy tokens. TTFT measures the first nonempty streamed token on loopback. Prefill uses worker prompt timing. Decode divides 127 by the interval between first and last output. The model was already loaded and all modes had been warmed on a separate 2,560-token input. Timings exclude model loading, initial packing, the gateway and WebUI.

| Configuration | TTFT (s) | Prefill (tok/s) | Decode (tok/s) | MTP accepted / drafted | Matching initial IDs |
|---|---:|---:|---:|---:|---:|
| Original kernels | 78.402 | 326.80 | 22.20 | 79 / 96 | 128 |
| Prepacked weights | 76.810 | 333.33 | 22.06 | 79 / 96 | 128 |
| Grouped verification | 77.346 | 331.03 | 23.99 | 79 / 95 | 62 |

All three modes used the same instrumented worker with the same allocations. No cache compaction was applied. The original kernel run matched the prior 128-token reference. Each candidate matched all 32 warm-up IDs. This was a single pass in the order shown. Small differences in TTFT can come from normal variation, especially for the grouped kernel, which runs during verification.

## Weight prepacking

The [repacker](../../infra/rig/bonsai/trials/pack.cu) creates 36-byte blocks of 128 weights with an FP32 scale. Two bits per digit allow shifts and masks to supply four DP4A bytes. Memory limits allowed 56, 56 and 59 matrices in pipeline order, using 939,294,720 extra bytes per card. All remaining matrices retained the original path. This tested partial coverage. The original weights remained resident for fallback.

On a 5,120 by 17,408 projection, the median of the final ten of thirteen calls fell from 7.583 to 7.079 ms at 512 rows. At three rows it rose from 0.203 to 0.214 ms. Both outputs were byte-identical to the originals. End-to-end prepacking saved 1.592 s in this run. After 25,084 prompt tokens, baseline elapsed time was already 69.68 s and prepacking took 69.26 s. The final 516 tokens and pipeline drain account for only part of the gap to 30 seconds.

## Grouped verification

The [verification kernel](../../infra/rig/bonsai/trials/gqa_wrap.cuh) shares Q4_0 K/V across six query heads and three speculative positions. All three stages logged execution at a padded KV length of 25,856. The first differing greedy token was number 63. Different generated continuations affect speculative acceptance, so the 8.1% observed decode improvement needs confirmation with fixed token replay. The comparison stopped before combining kernels.

An [independent synthetic check](../../infra/rig/bonsai/trials/check.cpp) used 25,856 rows, three causal masks admitting 25,601 through 25,603 positions, four KV heads and 24 query heads. Maximum absolute error against FP64 was 2.51e-7 for the original path and 1.62e-7 for grouped verification. This checks one attention operation. It cannot establish full-model quality or identify the cause of the token difference.

## Restoration

The first temporary directory was invisible to the service under PrivateTmp. The guard restored the original worker and the trial reran from a private application directory. After the comparison, the transient override was absent, the original bank3 launcher was active without the experiment flag, and the authenticated production worker on 8082 passed health and an eight-token generation check. Neither candidate was deployed. See the [operating notes](../../docs/operations/bonsai-latency.md#service-b-kernel-comparison).
