---
status: proposed
date: 2026-12-17
deciders: Yash (asked for the cluster to be reachable outside school and approved serving a Mac mini model publicly, 2026-12-17)
---

# 0019. The Mac mini cluster serves one small model in the public API, through a front door on #0

## Context

The team asked for the Mac mini cluster to be usable from outside the school network, including its model in the public API at `ai.opencodingsociety.com/v1`. The [eight-model sweep](../../evidence/captures/2026-12-17-macmini-model-sweep.md) measured what the 30 workers (i5-4278U, 16 GB, 5,400 RPM disks) can do:

- **Small models, one per node:** Qwen3.5-4B scored 78% HumanEval+ at ~4.6 tok/s for a lone stream and 118 tok/s across the cluster.
- **MoE models on 2-node RPC pairs:** about 90% at ~1.6-1.9 tok/s per stream.

EC2's gateway reaches hosts only over NetBird, and the Mac minis' llama.cpp ports are firewalled to the cluster's wired addresses. The GPU rigs have one orchestrator each that maps a model to a single worker.

## Options considered

1. **One llama-server per worker, behind an Nginx front door on #0** (least connections, the gateway's key in, a node key out), and one new gateway lane.
2. **The existing orchestrator on #0.** It routes one model to one worker, so it would need a pool feature first.
3. **Thirty LiteLLM deployments of the same model.** This needs a NetBird path from EC2 to every Mac mini, and it bypasses the gateway's wait line.
4. **A MoE pair tier (Gemma 4 26B-A4B or Qwen3.6-35B-A3B).** Better answers, but each stream is 2-3× slower, prompts run at ~8 tok/s, and the pairs depend on RPC, which OOM-killed every pair host once.

## Decision

We chose **option 1 with Qwen3.5-4B** (`qwen3.5:4b`):

- **Why this model:** it's the best of the sweep's single-node models. Each node serves one stream, with no RPC.
- **Why the front door:** it keeps the per-hop key pattern of the rigs ([0012](./0012-gateway-routes-rig2-with-stored-key.md)). EC2 only needs to reach #0, on two ports (NetBird policy `gateway-to-head`).
- **Settings:**
  - Thinking is off by default; at ~4.6 tok/s a thinking pass takes minutes.
  - The gateway lets 30 requests run at once, one per worker.

## Consequences

- **Good:**
  - A fourth public model, and new capacity, without touching the GPU rigs.
  - Swapping the model is a change to `ocs_llm_*` in `group_vars` and the alias in two EC2 files.
  - A node that fails is skipped by the front door.
- **Bad / accepted trade-offs:**
  - Slow for long prompts: prompt processing runs at ~12 tok/s, so a 2,000-token prompt waits about 3 minutes before the first token.
  - Half the nodes throttle near 100 °C under sustained load (rack airflow, [hardware](../architecture/hardware.md)).
  - #0 is now a single point of failure for this model, the dashboard and the LAN route.
- **Follow-up work:**
  - A second front door or routing peer.
  - Prometheus scraping `ocs-llm`'s `--metrics`.
  - Revisit the model once a MoE pair tier is stable.

## Differs from the blueprint?

Yes. The blueprint's serving plan is the GPU rigs. The Mac minis came later as a Ray cluster for the class. Evidence that would make us switch back: the tier sees little use, or its slowness generates complaints.
