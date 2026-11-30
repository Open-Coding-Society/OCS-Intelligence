---
status: proposed
date: 2026-11-30
---

# 0014. Serve Ternary Bonsai 2.5 27B on one GTX 1070

## Context

Worker B served Gemma across four GTX 1070s. Each cross-card transfer uses the rig's PCIe x1 risers. The [Bonsai PTQ1_0 checkpoint](https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF/blob/main/Ternary-Bonsai-2.5-27B-PTQ1_0-mtp.gguf) is 6.23 GB on disk and can be tested against the 8 GB available on one card.

## Options considered

1. Retain the existing sharded Worker B configuration.
2. Use one GPU for Bonsai in the existing Worker B lane.

## Decision

Use the exact Bonsai MTP checkpoint with one visible GPU and a separate PrismML runtime. Keep Worker A's Qwen service and route. Base Worker B's context and slot count on what fits on one card during live verification.

## Consequences

- Worker B needs a separate Pascal-compatible build of the [PrismML fork](https://github.com/PrismML-Eng/llama.cpp/releases/tag/prism-b12128-d7b2896).
- Clients select `bonsai2.5:27b` after cutover. The single card must hold the model and the active slots' KV caches.

## Differs from the blueprint?

Yes. This is a lane B model and GPU assignment change under §4 and §5. See [status](../status.md) for the live configuration after verification.
