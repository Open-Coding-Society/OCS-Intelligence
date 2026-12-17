---
status: current
last_verified: 2026-09-29
---

# Configuration reference

Environment variables from `gateway/config.py`, `orchestrator/config.py`, and the templates in [`infra/`](../../infra/). See [status](../status.md) for the live configuration. Real values live in `0600` env files on each host ([paths](./hosts.md#paths-on-disk)) and **never** in git.

## Client (`.env` on your machine)

Copy [`.env.example`](../../.env.example) to `.env`. Read by `scripts/demo.py`, `scripts/request.sh`, and `benchmark/`.

| Variable | Default | Meaning |
|---|---|---|
| `OCS_BASE_URL` | `https://ai.opencodingsociety.com/v1` | API base URL |
| `OCS_API_KEY` | — (required) | Student key. Ask an operator. |
| `NETBIRD_API_TOKEN` | — (operators only) | NetBird personal access token for the management API (`https://api.netbird.io`). Read by [`infra/netbird/apply.py`](../../infra/netbird/apply.py). Needs an **admin** service user; a `user`-role token gets 403 on writes. |
| `MASTERMAC_GRAFANA_ADMIN_PASSWORD` | — (operators only) | Grafana's `admin` password on the cluster head (#0), set by the playbook's `monitoring` tag ([`tasks/monitoring.yml`](../../infra/macmini/ansible/tasks/monitoring.yml)). Viewing needs no login (anonymous Viewer, localhost only). Not copied to #0's control-node `.env`, so a run from #0 leaves the password as it is. |
| `MACMINI_SUDO_PASSWORD`, `MACMINI_WIFI_SSID`, `MACMINI_WIFI_PASSWORD`, `NETBIRD_MACMINI_SETUP_KEY`, `NETBIRD_MACMINI_STICK_KEY` | — (operators only) | Read by the Mac mini playbook (the stick key by `make_stick.py`, which copies it onto the FIX stick) ([set up the Mac minis](../operations/set-up-mac-minis.md)): `ocs`'s sudo password, the `OCS_Intel` Wi-Fi the Mac minis join, and the NetBird setup key they join with. |
| `FLINT_ADMIN_PASSWORD` | — (operators only) | Admin password of the GL.iNet Flint 2 (web UI at `http://192.168.8.1`, and SSH as `root`). See [network: DHCP on the Flint](../architecture/network.md#dhcp-on-the-flint). |

## Admission gateway (EC2, `/etc/ocs-gateway/gateway.env`)

Template: [`infra/ec2/gateway.env.template`](../../infra/ec2/gateway.env.template).

| Variable | Default | Meaning |
|---|---|---|
| `UPSTREAM_URL` | `http://100.75.123.203:9000` | Rig orchestrator |
| `GATEWAY_INBOUND_API_KEY` | empty (required) | Credential LiteLLM sends to the EC2 admission gateway |
| `RIG1_UPSTREAM_API_KEY` | empty (required) | Credential the gateway sends to Rig 1. Include it in the Rig 1 orchestrator allowlist. |
| `GROUP_A_MODEL_ALIAS` | `qwen3.8:27b` | Model name for lane A |
| `GROUP_B_MODEL_ALIAS` | `bonsai2.5:27b` | Model name for lane B. Set it empty (`GROUP_B_MODEL_ALIAS=`) for no lane B (Rig 2) |
| `GROUP_A_INFLIGHT` | `1` | Lane A requests running at once |
| `GROUP_B_INFLIGHT` | `1` | Lane B requests running at once |
| `MAX_WAITERS_PER_WORKER` | `4` | Waiting requests per lane before a 429 |
| `KEEPALIVE_INTERVAL_SECONDS` | `15` | How often waiting streams get `: queued` |
| `CONNECT_TIMEOUT_SECONDS` | `5` | Connect timeout to the orchestrator |
| `UPSTREAM_TIMEOUT_SECONDS` | `3600` | Read timeout to the orchestrator |
| `RIG2_MODEL_ALIAS` | empty | Model name for the Rig 2 lane ([0012](../decisions/0012-gateway-routes-rig2-with-stored-key.md)). Empty means no Rig 2 lane. Template: `qwen3.6:35b-a3b` |
| `RIG2_UPSTREAM_URL` | `http://100.75.127.192:9000` | Rig 2 orchestrator |
| `RIG2_UPSTREAM_API_KEY` | empty | Private credential the gateway sends to Rig 2. Include it in Rig 2's `PUBLIC_API_KEYS` when that lane is enabled. |
| `RIG2_INFLIGHT` | `2` | Rig 2 lane requests running at once (Rig 2's `PARALLEL`) |
| `MACMINI_MODEL_ALIAS` | empty | Model name for the Mac mini lane ([0019](../decisions/0019-mac-mini-model-in-the-public-api.md)). Empty means no lane. Live: `qwen3.5:4b` |
| `MACMINI_UPSTREAM_URL` | `http://100.75.222.204:9000` | The front door on Mac mini #0 (its NetBird IP) |
| `MACMINI_UPSTREAM_API_KEY` | empty | Private credential the gateway sends to the front door: `/etc/ocs-llm/front.key` on #0 |
| `MACMINI_INFLIGHT` | `30` | Mac mini lane requests running at once (one per worker) |

The gateway requires distinct, non-placeholder credentials on its enabled hops. See [EC2 deployment](../operations/deploy-ec2.md) for the key service and [key operations](../operations/api-keys.md) for student credentials.

What the lane numbers mean in practice: [gateway capacity](../architecture/gateway.md#capacity-what-survive-concurrent-requests-actually-means).

## Open WebUI sign-in check and student keys (EC2, `/etc/ocs-webui-auth/webui-auth.env`)

Read by [`webui_auth/main.py`](../../webui_auth/main.py). Template: [`infra/ec2/webui-auth.env.template`](../../infra/ec2/webui-auth.env.template). Why it exists: [0017](../decisions/0017-open-webui-sign-in-with-ocs-accounts.md).

| Variable | Default | Meaning |
|---|---|---|
| `OCS_FLASK_URL` | `https://flask.opencodingsociety.com` | Flask backend whose `GET /api/id` says who a cookie belongs to |
| `OCS_JWT_COOKIE` | `jwt_python_flask` | Name of Flask's login cookie (Flask `JWT_TOKEN_NAME`) |
| `OCS_EMAIL_DOMAIN` | `users.ai.opencodingsociety.com` | Open WebUI account address is `<uid>@` this domain. Changing it orphans every account |
| `OCS_ADMIN_UIDS` | empty | Comma-separated OCS uids that become Open WebUI admins. Everyone else is `user` |
| `OCS_ALLOW_LIMITED` | `false` | Let guest (Flask `limited`) accounts in |
| `OCS_CACHE_SECONDS` | `60` | How long an answer is reused per token. Also the longest an OCS logout takes to reach Open WebUI |
| `OCS_CACHE_MAX_ENTRIES` | `5000` | Cached tokens kept, oldest dropped first |
| `OCS_TIMEOUT_SECONDS` | `5` | Timeout for the Flask call |
| `LITELLM_MASTER_KEY` | — (required for keys) | LiteLLM master key, in the separate root-only `/etc/ocs-webui-auth/litellm.env` (copied from `/etc/ocs-key-service/.env`) |
| `OCS_LITELLM_URL` | `http://127.0.0.1:4000` | LiteLLM, used to make, check and revoke student keys |
| `OCS_KEY_DB` | `/var/lib/ocs-webui-auth/keys.db` | Each student's key, so the profile can show it again ([0018](../decisions/0018-ocs-linked-litellm-keys.md)) |
| `OCS_PAGES_ORIGINS` | `https://pages.opencodingsociety.com` | Comma-separated origins allowed to call `/ocs/key` with the OCS cookie (CORS), and to regenerate |
| `OCS_PUBLIC_API_URL` | `https://ai.opencodingsociety.com/v1` | Base URL shown with the key |
| `OCS_CHAT_URL` | `https://ai.opencodingsociety.com/` | Chat site link shown with the key |
| `OCS_KEY_RPM_LIMIT` | `0` | Requests per minute for each new key. 0 means no limit |
| `OCS_KEY_MAX_PARALLEL` | `0` (EC2: `2` since 2026-12-08) | Requests at once for each new key. 0 means no limit |

## Orchestrator (rig, `/etc/ocs-orchestrator/orchestrator.env`)

Templates: [`infra/rig/orchestrator.env.template`](../../infra/rig/orchestrator.env.template) (Rig 1), [`infra/rig2/orchestrator.env.template`](../../infra/rig2/orchestrator.env.template) (Rig 2).

| Variable | Default | Meaning |
|---|---|---|
| `GROUP_A_URL` | `http://127.0.0.1:8081` | Worker A |
| `GROUP_B_URL` | `http://127.0.0.1:8082` | Worker B |
| `GROUP_A_MODEL_ALIAS` | `qwen3.8:27b` | Model served by A |
| `GROUP_B_MODEL_ALIAS` | `bonsai2.5:27b` | Model served by B. Set it empty to skip Worker B (Rig 2) |
| `WORKER_API_KEY` | empty | Secret the orchestrator sends to the workers (same value as in the worker env) |
| `PUBLIC_API_KEYS` | empty | Comma-separated private credentials for authenticated integrations. An empty allowlist rejects requests to `/v1/`. |
| `QUEUE_CAPACITY_PER_WORKER` | `16` | In-flight count above which the orchestrator returns 429 |
| `CONNECT_TIMEOUT_SECONDS` | `5` | Connect timeout to workers |
| `RESPONSE_HEADER_TIMEOUT_SECONDS` | `600` | Read timeout for blocking requests |
| `STREAM_IDLE_TIMEOUT_SECONDS` | `300` (Rig 1 sets `3600`) | Worker HTTP read timeout. Rig 1's larger value gives long prompts time to prefill. |
| `HEALTH_INTERVAL_SECONDS` | `5` | Worker health poll interval |

## Workers (rig, `/etc/ocs-intelligence/worker-*.env`)

Templates: [`infra/rig/worker-a.env.template`](../../infra/rig/worker-a.env.template), [`infra/rig/worker-b.env.template`](../../infra/rig/worker-b.env.template). Used by the `llama-server` command line in the systemd units.

| Variable | Worker A | Worker B | Meaning |
|---|---|---|---|
| `CUDA_VISIBLE_DEVICES` | GPUs 1, 3, 5, 7 by UUID | GPU 4 by UUID | Which cards the worker can use ([UUIDs](../architecture/hardware.md)) |
| `DEFAULT_MODEL_GGUF` / `SPEED_MODEL_GGUF` | `…/qwen3.8-27b-q4_k_m.gguf` | `…/Ternary-Bonsai-2.5-27B-PTQ1_0-mtp.gguf` | Model file |
| `DEFAULT_MODEL_ID` / `SPEED_MODEL_ID` | `qwen3.8:27b` | `bonsai2.5:27b` | `--alias`, the public model name |
| `CONTEXT_SIZE` | `163840` | `81920` | Total `--ctx-size` across slots |
| `PARALLEL` | Fixed at one in the unit | `1` | Match Worker B's slot count to `GROUP_B_INFLIGHT` on EC2 |
| `TENSOR_SPLIT` | `1,1,1,1` | — | `--tensor-split` across Worker A's visible GPUs |
| `LLAMA_EXTRA_ARGS` | `--cache-ram 4096 --spec-type ngram-mod --spec-ngram-mod-n-match 24 --spec-ngram-mod-n-min 48 --spec-ngram-mod-n-max 64` | `--cache-ram 4096 --ubatch-size 256` | Extra `llama-server` flags split into separate arguments |
| `WORKER_API_KEY` | secret | same secret | `--api-key` |

Worker A’s deployed [Inkling drop-in](../../infra/rig/ocs-llama-a.service.d/90-inkling.conf) overrides its template’s model, alias, context, extra arguments and runtime: it uses `inkling2-mini:26b`, an 8192-token context, a layer split and no warmup or prompt cache. The Worker A env values above retain the Qwen rollback configuration. The Rig 1 orchestrator and EC2 gateway templates set their lane A alias to `inkling2-mini:26b`; the code defaults in the tables remain unchanged. Both units set `--n-gpu-layers 999 --cont-batching --slots`. Worker B selects its visible `CUDA0` device with `--split-mode none`, Flash Attention, and a `q4_0` KV cache. See [workers](../architecture/workers.md) for the runtime and configuration rationale.
