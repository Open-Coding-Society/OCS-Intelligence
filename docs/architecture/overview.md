---
status: current
last_verified: 2026-09-18
---

# Architecture overview

The system defined by the deployment files. See [status](../status.md) for the last verified live setup.

## What it does

Students call `https://ai.opencodingsociety.com/v1` with OpenAI-compatible clients. Their requests are answered by open-weight models running on donated GTX 1070s in the school. The browser chat UI (Open WebUI) stays at `/`.

The hard constraints that shape everything:

- **Old GPUs.** GTX 1070s are Pascal (`sm_61`) with 8 GB each, on PCIe Gen1 x1 risers with no NVLink ([hardware](./hardware.md)).
- **A hostile network.** The district network blocks common tunnels ([network](./network.md)).
- **Few GPU slots, many students.** The rig can run 1 large and 2 small generations at once, and a class sends far more ([gateway](./gateway.md)).

## Request path

The [historical pipeline diagram](../visuals/pipeline.png) shows both rigs, the NetBird rules, and operator access before the Bonsai rollout.

```mermaid
flowchart LR
    subgraph client [Student machine]
        C[Copilot / curl]
        W[Browser]
    end
    subgraph ec2 [EC2 · public]
        N[Nginx · TLS]
        K[LiteLLM · student keys and usage]
        D[(PostgreSQL)]
        G[Admission gateway<br/>127.0.0.1:9100]
    end
    subgraph rig [GPU rig · NetBird only]
        O[Orchestrator :9000]
        A[Worker A · llama-server<br/>qwen3.8:27b · 4 GPUs]
        B[Worker B · llama-server · one GPU in Bonsai config]
        UI[Open WebUI :3000]
    end
    subgraph rig2 [GPU rig 2 · NetBird only]
        O2[Orchestrator :9000]
        M[Worker · llama-server<br/>qwen3.6:35b-a3b · 9 GPUs]
    end
    C -->|HTTPS /v1/*| N
    W -->|HTTPS /| N
    N -->|Chat and model catalog authorization| K
    K -->|Chat| G
    K -->|Keys and usage| D
    N -->|Authorized model catalog and health| G
    N -->|/ over NetBird| UI
    G -->|auth → wait line → proxy<br/>over NetBird| O
    O -->|by model name| A
    O -->|by model name| B
    UI -->|Rig 1 models: HTTPS /v1| N
    UI -->|Rig 2 model, over NetBird| O2
    O2 --> M
```

Open WebUI's backend calls models over the OpenAI API: Rig 1's through the public `/v1` (so through the gateway and wait line), Rig 2's straight to Rig 2's orchestrator ([0009](../decisions/0009-rig2-moe-behind-open-webui.md)).

Tokens stream back as Server-Sent Events. LiteLLM records completion usage and sends keepalives during quiet periods.

## Components

| Component | Runs on | Job | Doc |
|---|---|---|---|
| Nginx | EC2 | TLS, splits `/v1/` from `/` | [network](./network.md) |
| LiteLLM and PostgreSQL | EC2 | Public key verification, issuance, and per-key usage | [key operations](../operations/api-keys.md) |
| Admission gateway | EC2 | Checks the local service credential, holds per-model FIFO wait lines, and proxies to the rigs | [gateway](./gateway.md) |
| NetBird | both | Private overlay between EC2 and the rig. The rig has no public exposure. | [network](./network.md) |
| Orchestrator | rig | Routes by model, supplies the worker credential, and polls worker health | [orchestrator](./orchestrator.md) |
| Worker A / B | rig | `llama-server` processes pinned to GPU groups | [workers](./workers.md) |
| Open WebUI | rig (Docker) | Browser chat. The page skips the gateway; its calls to Rig 1's models go through it, its calls to Rig 2's model don't. | [hosts](../reference/hosts.md#ports) |

Addresses and ports: [hosts](../reference/hosts.md). Env vars: [configuration](../reference/configuration.md). Endpoints and errors: [API](../reference/api.md).

## Design principles

1. **Waiting happens on EC2. Inference happens on the rig.** The rig only ever receives work it can start right away ([decision 0005](../decisions/0005-admission-queue-on-ec2.md)).
2. **Speak OpenAI.** Students install nothing custom, and failures come back as standard HTTP codes (401 / 404 / 429) that Copilot already understands.
3. **Fewer PCIe hops per token.** Splitting the rig into GPU groups beats spanning all cards ([decision 0003](../decisions/0003-5-plus-2-gpu-split.md)).
4. Nginx handles TLS, LiteLLM manages public keys and usage, the gateway controls admission, and the rig handles routing and inference.

## Built vs planned

The [Week 0+1 deck](../sources/2026-09-28-week0-1-mentor-deck.md) shows a larger target architecture. This is what exists:

| Piece | State | Where it's tracked |
|---|---|---|
| Public `/v1` path, gateway, orchestrator, 2 workers | **Built** | this page |
| Per-student keys, revocation, and usage | In the [deployment files](../operations/deploy-ec2.md). Quotas are deferred. | [decision 0015](../decisions/0015-student-keys-on-ec2.md) |
| FastAPI broker with Redis (live state) + RDS (durable state) | Planned (deck slides 07–08, 21) | [roadmap](../project/roadmap.md) |
| Rig 2 (dev and test) | Worker (`qwen3.6:35b-a3b`) + orchestrator running; a second connection in Open WebUI | [status](../status.md) |
| Monitoring (Prometheus, GPU exporter, Grafana) | Planned | [roadmap](../project/roadmap.md) |
| Model bake-off | Not run | [roadmap](../project/roadmap.md) |
