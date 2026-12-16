---
date: 2026-12-15
---

# Offline Bonsai attention fitting

On one layer-59 KV head, training and evaluation used separate sets of 1,536 queries. Keeping 410 of 2,048 keys with 128-row chunks, 80 projected solver steps and Q4_0 values used 119,720 bytes including biases compared with 589,824 bytes. Relative attention-output L2 error on held-out queries was 14.11% median and 39.49% p90. Keeping 819 keys with 512-row chunks gave 7.00% median and 23.12% p90. These are head-output errors, not task accuracy.

A repeated-data 128,000-row stress test retained 25,600 rows with 7,475,200 bytes per KV head versus 36,864,000 bytes. CPU fitting took 26.69 s for one head.
