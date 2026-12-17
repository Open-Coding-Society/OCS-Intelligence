---
status: current
last_verified: 2026-10-19
---

# Hosts, ports, and paths

The single place for machine names, addresses, ports, on-disk paths, and service names. Other docs link here instead of repeating them. EC2 verified live over NetBird SSH on 2026-09-18, Rig 1 and Rig 2 on 2026-10-19, their hardware on 2026-10-20 (see [status](../status.md)).

## Machines

| Host | NetBird IP | LAN IP | Hostname | Role | OS / hardware |
|---|---|---|---|---|---|
| EC2 gateway | `100.75.172.167` | — | `ip-172-31-42-43` | Public TLS entry point, admission gateway, key service, Open WebUI | Ubuntu 24.04, AWS m5.large (`i-0d65a8dac0bf08ed8`, us-west-2b); root disk 75 GB gp3 `vol-0f97ec1bf53065f7b` since 2026-12-08 ([evidence](../../evidence/captures/2026-12-08-ec2-disk-grow.md)) |
| GL.iNet Flint 2 (router) | — | `192.168.8.1` | — | OCS LAN router, DHCP `.100`–`.249`, Wi-Fi `OCS_Intel`. Admin web UI and SSH `root`, password `FLINT_ADMIN_PASSWORD` ([network](../architecture/network.md#dhcp-on-the-flint)) | GL-MT6000, firmware 4.9.0 (OpenWrt) |
| GPU rig (Rig 1) | `100.75.123.203` | `192.168.8.112` | `ocs-intelligence-rig` | llama.cpp workers, orchestrator | Ubuntu 24.04.4, ASUS B250 Mining Expert, 8 × GTX 1070 ([hardware](../architecture/hardware.md)) |
| GPU rig (Rig 2) | `100.75.127.192` | `192.168.8.213` | `ocs-intelligence-rig2` | One llama.cpp worker (`qwen3.6:35b-a3b`), orchestrator | Ubuntu 24.04.3, Python 3.12.3, ASUS B250 Mining Expert, 1 × GTX 1080 Ti + 8 × GTX 1070 ([hardware](../architecture/hardware.md)) |
| Mac mini 25 ("silver", first set up) | `100.75.4.11` | `192.168.8.75` Wi-Fi, `192.168.8.35` wired (DHCP reservations) | `ocs-intelligence-macmini-25` | Reference node for the Ansible baseline ([setup](../operations/set-up-mac-minis.md)) | Ubuntu 26.04.1, `Macmini7,1`, i5-4278U, 16 GB |
| Mac mini 27 | `100.75.182.79` | `192.168.8.77` Wi-Fi, `192.168.8.37` wired (DHCP reservations) | `ocs-intelligence-macmini-27` | Set up by the FIX stick ([setup](../operations/set-up-mac-minis.md)) | Ubuntu 26.04.1, `Macmini7,1` |
| Mac mini 26 (doesn't boot since 2026-11-18) | `100.75.176.246` | `192.168.8.76` Wi-Fi, `192.168.8.36` wired (DHCP reservations) | `ocs-intelligence-macmini-26` | Set up by the FIX stick 2026-11-17; no video, no network: hardware | `Macmini7,1` |

The public API at `ai.opencodingsociety.com` and the [LiteLLM admin site](../operations/api-keys.md#operator-access) both resolve to EC2. SSH to either host goes through NetBird ([how](../guides/netbird-access.md)). LAN IPs are DHCP leases from the Flint 2 on the OCS LAN, seen on both rigs' `enp0s31f6` on 2026-10-22 and 2026-10-23 ([network](../architecture/network.md#the-ocs-lan)); the routing playbook says they're reserved on the router.

## Ports

The EC2 loopback ports for LiteLLM and PostgreSQL come from the [key service deployment files](../operations/deploy-ec2.md). Live verification is tracked in [status](../status.md).

| Host | Bind | Port | Service | Reachable from |
|---|---|---:|---|---|
| EC2 | `0.0.0.0` | 80, 443 | Nginx (`llm-relay` site) | Internet |
| EC2 | `127.0.0.1` | 4000 | LiteLLM key service and operator API | EC2 only |
| EC2 | `127.0.0.1` | 5433 | PostgreSQL for LiteLLM | EC2 only |
| EC2 | `127.0.0.1` | 9100 | `ocs-gateway` (admission gateway) | EC2 only (Nginx and LiteLLM) |
| EC2 | `127.0.0.1` | 9101 | `ocs-webui-auth` (Open WebUI sign-in check, [0017](../decisions/0017-open-webui-sign-in-with-ocs-accounts.md)). Running since 2026-12-07; Nginx checks every `/` request with it | EC2 only (Nginx) |
| EC2 | `127.0.0.1` | 3000 | Open WebUI ([0018](../decisions/0018-ocs-linked-litellm-keys.md)): `/opt/ocs-open-webui/compose.yaml` (host network, `HOST=127.0.0.1`), data in `/var/lib/ocs-open-webui`, secret in `/etc/ocs-open-webui/open-webui.env`. Serving `ai.opencodingsociety.com/` since 2026-12-07 | EC2 only (Nginx) |
| Rig | `0.0.0.0` | 9000 | `ocs-orchestrator` | EC2 and `outbound-only` peers over NetBird ([policies](../architecture/network.md#access-policies)), **and, by inference, anything on the OCS LAN**, other class groups included: `0.0.0.0` bind and `ufw` inactive on 2026-10-22 (not tested from another device). Uses a private allowlist |
| Rig | `127.0.0.1` | 8081 | `ocs-llama-a` (Worker A, `qwen3.8:27b`, 4 GPUs) | Rig only |
| Rig | `127.0.0.1` | 8082 | `ocs-llama-b` (Worker B, see [status](../status.md) for the live model) | Rig only |
| Rig 2 | `0.0.0.0` | 9000 | `ocs-orchestrator` (one model) | EC2 and `outbound-only` peers over NetBird (Rig 1 since `rigs-to-rigs` was removed on 2026-12-08: no) ([policies](../architecture/network.md#access-policies)), **and anything on the OCS LAN** (same as Rig 1) |
| Rig 2 | `127.0.0.1` | 8081 | `ocs-llama` (`qwen3.6:35b-a3b`, GPUs 1–8) | Rig 2 only |
| Mac mini #0 (`mastermac`, cluster head; NetBird `100.75.222.204`) | `127.0.0.1` | 9090 | Prometheus: every Mac mini's node exporter, Ray's metrics once a head runs ([`tasks/monitoring.yml`](../../infra/macmini/ansible/tasks/monitoring.yml)). Since 2026-12-08 | #0 only; from a laptop `ssh -L 9090:127.0.0.1:9090 ocs@<#0>` |
| Mac mini #0 | `127.0.0.1` and its NetBird IP `100.75.222.204` | 8099 | `ocs-dashboard`: the cluster wall display, full-screen on #0's monitor, and its `/api/state` JSON, from Prometheus ([`tasks/dashboard.yml`](../../infra/macmini/ansible/tasks/dashboard.yml)). Since 2026-12-16; on the NetBird IP since 2026-12-17 | #0; over NetBird: EC2 (`gateway-to-head`, serves it at `https://ai.opencodingsociety.com/cluster/` with OCS sign-in), operators and teammates. **Not** the OCS LAN |
| Mac mini #0 | `127.0.0.1` | 3000 | Grafana 13: home dashboard *OCS Fleet*, *Node Exporter Full*, Ray's dashboards; anonymous Viewer, `admin` for edits. Since 2026-12-08 | #0 only; `ssh -L 3000:127.0.0.1:3000 ocs@<#0>` |
| Mac mini #0 | `127.0.0.1` | 8265 | Ray dashboard (`ray-head`, since 2026-12-15; token auth, `~/.ray/auth_token`) | #0 only |
| Mac mini #0 | `192.168.8.10` (wired) | 6379 | Ray GCS (`ray-head`); the workers and drivers connect here, with the token | OCS LAN; token required |
| Mac mini #0 | NetBird IP `100.75.222.204` | 9000 | Nginx: the front door for `qwen3.5:4b`, over `ocs-llm` on #1-#30 ([`tasks/llm_serve.yml`](../../infra/macmini/ansible/tasks/llm_serve.yml)). Since 2026-12-17 | EC2 over NetBird (`gateway-to-head`), with the gateway's key; operators and teammates over NetBird. Not the LAN |
| Mac minis #1-#30 | `0.0.0.0` | 8080 | `ocs-llm` (`llama-server`, `qwen3.5:4b`, key required). Since 2026-12-17 | The cluster's wired addresses `.10`-`.40` only (`ocs-llama-firewall`), so in practice #0's front door |
| Every Mac mini | wired `.10+N` | Ray's own ports (raylet, object manager, workers; Ray picks them) | Ray worker traffic between nodes | OCS LAN; token required |
| Every Mac mini | `*` | 9100 | `prometheus-node-exporter` (baseline package) | **Anyone on the OCS LAN**, other class groups included (not firewalled) |
| Rig 2 | `127.0.0.1` | 8080 | `inferssd-systemd` OpenAI-compatible API (`/v1`, GPU 0) | Rig 2 host and [NetBird SSH tunnels](../guides/netbird-access.md#use-the-rig-2-inferssd-api) |

## systemd services

| Host | Unit | Repo copy |
|---|---|---|
| EC2 | `ocs-key-service.service` | [Compose and systemd files](../../infra/ec2/key-service/) |
| EC2 | `ocs-gateway.service` | [`infra/ec2/ocs-gateway.service`](../../infra/ec2/ocs-gateway.service) |
| Rig | `ocs-llama-a.service` | [`infra/rig/ocs-llama-a.service`](../../infra/rig/ocs-llama-a.service) |
| Rig | `ocs-llama-b.service` | [`infra/rig/ocs-llama-b.service`](../../infra/rig/ocs-llama-b.service) |
| Rig | `ocs-orchestrator.service` | [`infra/rig/ocs-orchestrator.service`](../../infra/rig/ocs-orchestrator.service) |
| Rig | `ollama.service` (+ `ollama.service.d/override.conf`) | [`infra/rig/ollama.service`](../../infra/rig/ollama.service), [`infra/rig/ollama-override.conf`](../../infra/rig/ollama-override.conf); **stopped**, kept as the fallback path |
| Rig 2 | `ocs-llama.service` | [`infra/rig2/ocs-llama.service`](../../infra/rig2/ocs-llama.service) |
| Rig 2 | `ocs-orchestrator.service` | [`infra/rig2/ocs-orchestrator.service`](../../infra/rig2/ocs-orchestrator.service) |
| Rig 2 | `ollama.service` | not in repo; disabled by `setup.sh` (it was only used to pull the model) |
| Mac minis #1-#30 | `ocs-llm.service` | written by [`tasks/llm_serve.yml`](../../infra/macmini/ansible/tasks/llm_serve.yml) |
| Mac mini #0 | `nginx.service` (site `ocs-llm`), `ocs-dashboard.service` | [`templates/ocs-llm-nginx.conf.j2`](../../infra/macmini/ansible/templates/ocs-llm-nginx.conf.j2), [`files/dashboard/`](../../infra/macmini/ansible/files/dashboard/) |

## Paths on disk

### EC2

| Path | What |
|---|---|
| `/opt/ocs-gateway/` | Gateway code + `.venv` (installed from PyPI) |
| `/etc/ocs-gateway/gateway.env` | Gateway env, mode `0600` (template: [`infra/ec2/gateway.env.template`](../../infra/ec2/gateway.env.template)) |
| `/var/lib/ocs-gateway/` | Gateway state dir |
| `/etc/nginx/sites-available/llm-relay` | Live Nginx site (repo copy: [`infra/ec2/llm-relay-nginx.conf`](../../infra/ec2/llm-relay-nginx.conf)) |
| `/etc/nginx/sites-available/llm-relay.bak.20260918T044602Z` | Nginx backup from before the gateway went live |
| `/etc/nginx/sites-available/ai2` | LiteLLM admin site. [Repo configuration](../../infra/ec2/ai2-nginx.conf) |
| `/etc/nginx/conf.d/websocket-upgrade.conf` | The `$connection_upgrade` map `llm-relay` uses; repo copy: [`infra/ec2/nginx-websocket-upgrade.conf`](../../infra/ec2/nginx-websocket-upgrade.conf) |
| `/etc/letsencrypt/live/ai.opencodingsociety.com/` | TLS certificate (Certbot) |

### Rig

| Path | What |
|---|---|
| `/usr/local/cuda-12.6/` | CUDA 12.6 toolkit (supports the GTX 1070's `sm_61`) |
| `/opt/llama.cpp/src/build/` | llama.cpp build. **Don't delete:** the installed binary's RUNPATH points here. |
| `/opt/llama.cpp/bin/` | Worker A's `llama-server` and `llama-bench` |
| `/opt/llama.cpp-prism/build/bin/` | Bonsai's separately built `llama-server` and runtime libraries |
| `/srv/ocs-intelligence/models/` | Model files and symlinks into Ollama's blob store |
| `/usr/share/ollama/.ollama/models/blobs/` | The actual model files |
| `/etc/ocs-intelligence/worker-{a,b}.env` | Worker env, mode `0600` (templates: [`infra/rig/`](../../infra/rig/)) |
| `/var/lib/ocs-intelligence/` | Worker state dir |
| `/opt/ocs-orchestrator/` | Orchestrator code + `.venv` (`--system-site-packages`, Ubuntu packages) |
| `/etc/ocs-orchestrator/orchestrator.env` | Orchestrator env, mode `0600` |
| Docker container `open-webui` | **Stopped 2026-12-08** (`--restart=no`); Open WebUI runs on EC2 now. Was started by hand: [`infra/rig/open-webui.sh`](../../infra/rig/open-webui.sh). Its volume is kept as an archive |
| `/var/lib/docker/volumes/open-webui/_data/webui.db` | Open WebUI's database, including its connection settings (`config` table). Backup from before the Rig 2 connection: `webui.db.bak-20261015` next to it |
| `/var/lib/ocs-orchestrator/` | Orchestrator state dir |

### Rig 2

Same layout as Rig 1 for CUDA (`/usr/local/cuda-12.6/`), llama.cpp (`/opt/llama.cpp/`, commit `b76b13379`), models (`/srv/ocs-intelligence/models/`, same `qwen3.8-27b-q4_k_m.gguf` blob), and the orchestrator (`/opt/ocs-orchestrator/`, `/etc/ocs-orchestrator/orchestrator.env`, `/var/lib/ocs-orchestrator/`). Differences:

| Path | What |
|---|---|
| `/etc/ocs-intelligence/worker.env` | The one worker's env, mode `0600`, written by [`setup.sh`](../../infra/rig2/setup.sh) (template: [`infra/rig2/worker.env.template`](../../infra/rig2/worker.env.template)) |
| `/opt/ocs-orchestrator/.venv` | Installed from **PyPI**: Rig 2 can reach it, Rig 1 can't |
| `/home/ocs/OCS-Intelligence/` | A clone of this repo, owned by user `ocs` |
| `/srv/ocs-intelligence/models/qwen3.6-35b-a3b-ud-q4_k_xl.gguf` | The served model: a plain file from Hugging Face (`unsloth/Qwen3.6-35B-A3B-GGUF`, 22,360,456,160 B, SHA-256 `707a55a8…4f450`), not an Ollama blob |
| `/root/ocs-deploy/` | The orchestrator bundle copied in on 2026-10-15, the temporary `PUBLIC_API_KEYS` value, `worker.env.bak-qwen3.8` (the env from before the model switch), and `pull-moe.sh`, the model download script (repo copy: [`infra/rig2/pull-moe.sh`](../../infra/rig2/pull-moe.sh)) |
| Docker container `inferssd-systemd` | `/root/start.sh` launches InferSSD on GPU 0 (GTX 1080 Ti). See [status](../status.md#components) for the running version and [the launch script](../../infra/rig2/inferssd-start.sh) for its flags. The `inferssd-data` volume (`/var/lib/docker/volumes/inferssd-data/_data`) is mounted at `/root/.local/share/inferssd`. |

### Model files

| Symlink in `/srv/ocs-intelligence/models/` | Ollama blob | Size |
|---|---|---|
| `qwen3.8-27b-q4_k_m.gguf` | `sha256-f5f1dd8920d417aac2718b0bda3403da274301efdd6760b4f0f4b864ff2ad57d` | 16,810,714,464 B |

Worker B's template points to a plain Bonsai GGUF in the same directory. The download and checksum are in the [rig deployment guide](../operations/deploy-rig.md#3-model-files).
