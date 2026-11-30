---
status: current
last_verified: 2026-09-29
---

# Configuration reference

Every environment variable, with its default taken from the code (`gateway/config.py`, `orchestrator/config.py`) and the templates in [`infra/`](../../infra/). Checked against the code on 2026-09-29. Real values live in `0600` env files on each host ([paths](./hosts.md#paths-on-disk)) and **never** in git.

## Client (`.env` on your machine)

Copy [`.env.example`](../../.env.example) to `.env`. Read by `scripts/demo.py`, `scripts/request.sh`, and `benchmark/`.

| Variable | Default | Meaning |
|---|---|---|
| `OCS_BASE_URL` | `https://ai.opencodingsociety.com/v1` | API base URL |
| `OCS_API_KEY` | — (required) | Student key. Ask an operator. |
| `NETBIRD_API_TOKEN` | — (operators only) | NetBird personal access token for the management API (`https://api.netbird.io`). Read by [`infra/netbird/apply.py`](../../infra/netbird/apply.py). Needs an **admin** service user; a `user`-role token gets 403 on writes. |
| `MACMINI_SUDO_PASSWORD`, `MACMINI_WIFI_SSID`, `MACMINI_WIFI_PASSWORD`, `NETBIRD_MACMINI_SETUP_KEY`, `NETBIRD_MACMINI_STICK_KEY` | — (operators only) | Read by the Mac mini playbook (the stick key by `make_stick.py`, which copies it onto the FIX stick) ([set up the Mac minis](../operations/set-up-mac-minis.md)): `ocs`'s sudo password, the `OCS_Intel` Wi-Fi the Mac minis join, and the NetBird setup key they join with. |
| `FLINT_ADMIN_PASSWORD` | — (operators only) | Admin password of the GL.iNet Flint 2 (web UI at `http://192.168.8.1`, and SSH as `root`). See [network: DHCP on the Flint](../architecture/network.md#dhcp-on-the-flint). |

## Admission gateway (EC2, `/etc/ocs-gateway/gateway.env`)

Template: [`infra/ec2/gateway.env.template`](../../infra/ec2/gateway.env.template).

| Variable | Default | Meaning |
|---|---|---|
| `UPSTREAM_URL` | `http://100.75.123.203:9000` | Rig orchestrator |
| `PUBLIC_API_KEYS` | empty | Comma-separated student keys. **If empty, any Bearer token is accepted.** Always set it. |
| `GROUP_A_MODEL_ALIAS` | `qwen3.8:27b` | Model name for lane A |
| `GROUP_B_MODEL_ALIAS` | `bonsai2.5:27b` | Model name for lane B. Set it empty (`GROUP_B_MODEL_ALIAS=`) for no lane B (Rig 2) |
| `GROUP_A_INFLIGHT` | `1` | Lane A requests running at once |
| `GROUP_B_INFLIGHT` | `2` | Lane B requests running at once |
| `MAX_WAITERS_PER_WORKER` | `4` | Waiting requests per lane before a 429 |
| `KEEPALIVE_INTERVAL_SECONDS` | `15` | How often waiting streams get `: queued` |
| `CONNECT_TIMEOUT_SECONDS` | `5` | Connect timeout to the orchestrator |
| `UPSTREAM_TIMEOUT_SECONDS` | `3600` | Read timeout to the orchestrator |
| `RIG2_MODEL_ALIAS` | empty | Model name for the Rig 2 lane ([0012](../decisions/0012-gateway-routes-rig2-with-stored-key.md)). Empty means no Rig 2 lane. Template: `qwen3.6:35b-a3b` |
| `RIG2_UPSTREAM_URL` | `http://100.75.127.192:9000` | Rig 2 orchestrator |
| `RIG2_UPSTREAM_API_KEY` | empty | Key the gateway sends to Rig 2 **instead of the caller's**: Rig 2's existing Open WebUI key (one of Rig 2's `PUBLIC_API_KEYS`). Never give it to students |
| `RIG2_INFLIGHT` | `2` | Rig 2 lane requests running at once (Rig 2's `PARALLEL`) |

What the lane numbers mean in practice: [gateway capacity](../architecture/gateway.md#capacity-what-survive-concurrent-requests-actually-means).

## Orchestrator (rig, `/etc/ocs-orchestrator/orchestrator.env`)

Templates: [`infra/rig/orchestrator.env.template`](../../infra/rig/orchestrator.env.template) (Rig 1), [`infra/rig2/orchestrator.env.template`](../../infra/rig2/orchestrator.env.template) (Rig 2).

| Variable | Default | Meaning |
|---|---|---|
| `GROUP_A_URL` | `http://127.0.0.1:8081` | Worker A |
| `GROUP_B_URL` | `http://127.0.0.1:8082` | Worker B |
| `GROUP_A_MODEL_ALIAS` | `qwen3.8:27b` | Model served by A |
| `GROUP_B_MODEL_ALIAS` | `bonsai2.5:27b` | Model served by B. Set it empty to skip Worker B (Rig 2) |
| `WORKER_API_KEY` | empty | Secret the orchestrator sends to the workers (same value as in the worker env) |
| `PUBLIC_API_KEYS` | empty | Student keys accepted. **If empty, any Bearer token is accepted.** |
| `QUEUE_CAPACITY_PER_WORKER` | `16` | In-flight count above which the orchestrator returns 429 |
| `CONNECT_TIMEOUT_SECONDS` | `5` | Connect timeout to workers |
| `RESPONSE_HEADER_TIMEOUT_SECONDS` | `600` | Read timeout for blocking requests |
| `STREAM_IDLE_TIMEOUT_SECONDS` | `300` | Read timeout between stream chunks |
| `HEALTH_INTERVAL_SECONDS` | `5` | Worker health poll interval |

## Workers (rig, `/etc/ocs-intelligence/worker-*.env`)

Templates: [`infra/rig/worker-a.env.template`](../../infra/rig/worker-a.env.template), [`infra/rig/worker-b.env.template`](../../infra/rig/worker-b.env.template). Used by the `llama-server` command line in the systemd units.

| Variable | Worker A | Worker B | Meaning |
|---|---|---|---|
| `CUDA_VISIBLE_DEVICES` | GPUs 1, 3, 5, 7 by UUID | GPU 4 by UUID | Which cards the worker can use ([UUIDs](../architecture/hardware.md)) |
| `DEFAULT_MODEL_GGUF` / `SPEED_MODEL_GGUF` | `…/qwen3.8-27b-q4_k_m.gguf` | `…/Ternary-Bonsai-2.5-27B-PTQ1_0-mtp.gguf` | Model file |
| `DEFAULT_MODEL_ID` / `SPEED_MODEL_ID` | `qwen3.8:27b` | `bonsai2.5:27b` | `--alias`, the public model name |
| `CONTEXT_SIZE` | `163840` | `32768` | Total `--ctx-size` across slots |
| `PARALLEL` | Fixed at one in the unit | `2` | Match Worker B's slot count to `GROUP_B_INFLIGHT` on EC2 |
| `TENSOR_SPLIT` | `1,1,1,1` | — | `--tensor-split` across Worker A's visible GPUs |
| `LLAMA_EXTRA_ARGS` | `--cache-ram 4096 --spec-type ngram-mod --spec-ngram-mod-n-match 24 --spec-ngram-mod-n-min 48 --spec-ngram-mod-n-max 64` | `--cache-ram 4096` | Extra `llama-server` flags, split into separate arguments. Chosen by measurement ([evidence](../../evidence/captures/2026-11-03-rig1-speed-tuning.md)) |
| `WORKER_API_KEY` | secret | same secret | `--api-key` |

Both units set `--n-gpu-layers 999 --cont-batching --slots --warmup`. Worker A uses a layer split. Worker B selects its visible `CUDA0` device with `--split-mode none`, Flash Attention, and a `q8_0` KV cache. See [workers](../architecture/workers.md) for the runtime and configuration rationale.
