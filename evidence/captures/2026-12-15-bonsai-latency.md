---
date: 2026-12-15
---

# Rig 1 Service B latency

## Direct worker tests

The release candidate was tested on the three production GPUs using a private loopback port. These are single streamed, greedy, 128-output-token measurements with the model loaded. Decode excludes the first token. The interleaved test inserted a dissimilar 222-token request between the two replays.

| Input tokens | Run | Reused | TTFT (s) | Decode (tok/s) |
|---:|---|---:|---:|---:|
| 5,824 | Cold | 0 | 20.227 | 29.92 |
| 5,824 | Immediate repeat | 5,820 | 0.333 | 30.14 |
| 5,824 | After switch | 5,820 | 0.430 | 30.00 |
| 25,600 | Cold | 0 | 81.526 | 20.84 |
| 25,600 | Immediate repeat | 25,596 | 0.336 | 21.05 |
| 25,600 | After switch | 25,596 | 0.487 | 20.96 |

All 128 output IDs matched for each replay. The long output matched the previous reference. In the 1,536-token switch test, changing the last 12 tokens reused 1,020 tokens and the output matched a cold computation. Production passed the separate 1,536-token smoke and changed-suffix checks. The rollout verifier confirmed the promoted PID and health. Later production logs also recorded a successful cross-request restore of 5,927 rows in 14.27 ms.

## Cost of a cold prompt

25,084 tokens took 72.66 s. The final two prompt segments brought evaluation to 81.516 s, or 314.05 tok/s. The measured final portion includes pipeline drain and checkpoint boundaries. Restoring 25,727 saved rows took 31.87 ms. Eliminating checkpoint copies alone cannot achieve 853.3 tok/s.

A prior tuned, single-card 25,600-token trace spent 102.60 s in quantized matmul, 33.58 s in attention GEMMs and masked exponentiation, and 9.86 s in recurrent kernels out of 182.08 s. Even ideal three-way division of that matmul time is 34.2 s at the same kernel throughput. This is an estimate based on the earlier trace. The main cold-path opportunity is fewer or faster dense projections, followed by attention and pipeline drain.

An earlier optimized verification trace covered 48 rounds in 5.886 s. PTQ1 matrix-vector kernels took 2.728 s, flash attention took 1.615 s, copy-only intervals took 0.304 s and the remaining time covered other kernels and gaps. The current 25,600-token run accepted 79 of 96 draft tokens. At 30 tok/s the 127 inter-token intervals must fit in 4.23 s, down from 6.09 s. The attention kernel alone cannot cover the full gap at that acceptance rate.

See the [rollout and rollback instructions](../../docs/operations/bonsai-latency.md#service-b-checkpoints).
