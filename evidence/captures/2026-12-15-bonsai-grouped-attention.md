---
date: 2026-12-15
---

# Offline Bonsai grouped CUDA attention

The 128,000 logical row fixture repeated recorded K/V and retained 25,600 physical prefix rows. The CUDA test used four KV heads and three query positions. The initial kernel took 6.478 ms and the grouped kernel took 1.492 ms. The grouped result agreed with the compact CPU reference within 0.000014 maximum absolute error. This measured one attention operation with tiled data. The live worker used exact Q4_0 KV.
