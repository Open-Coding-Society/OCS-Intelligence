---
date: 2026-12-07
---

# EC2: staging Open WebUI and the OCS sign-in check

The first step of [0018](../../docs/decisions/0018-ocs-linked-litellm-keys.md) (Open WebUI moves to EC2) and [0017](../../docs/decisions/0017-open-webui-sign-in-with-ocs-accounts.md) (OCS sign-in). Done over NetBird SSH to EC2 (`root@100.75.172.167`) and Rig 1 (read-only). Public traffic is unchanged: Nginx `/` still goes to Open WebUI on Rig 1.

## EC2 before

- m5.large: 2 vCPU, 7,820 MiB RAM, about 4,716 MiB available, no swap. Disk `/`: 48 GB, 35 GB used, 13 GB free.
- Running: LiteLLM (1.15 GiB) and PostgreSQL (60 MiB) from the key service, `ocs-gateway`, and Nginx. Also `kasm_api` and `kasm_manager` 1.18.1 (created 2026-02-03). `kasm_api` was restarting and `kasm_manager` was unhealthy; neither was touched.
- Certificates (`certbot certificates`): `ai.opencodingsociety.com` is valid until 2027-02-07, and `ai2.` until 2027-01-13. Two Kasm certificates have expired, which is why `snap.certbot.renew.service` shows `failed`. The `ai.` renewal itself works.

## Open WebUI on Rig 1 (read-only)

- Image `ghcr.io/open-webui/open-webui:main` (7.16 GB, reports 0.11.3), using 739 MiB of memory. Database migration head `d4c1a8e37b62`.
- Data volume: 1.1 GB. Of that, the cache (embedding models 923 MB, Whisper 142 MB) can be dropped. `webui.db` is 3.2 MB.
- 7 users (2 admins, all `@gmail.com`) and 47 chats.
- Connections: index 0 is `https://ai.opencodingsociety.com/v1` (enabled). Index 1 is Rig 2 direct, and index 2 is `https://ollama.com/v1`; both are disabled. `auth.enable_api_keys = true`, `ui.enable_signup = false`, `ollama.enable = false`, and RAG uses the local `sentence-transformers/all-MiniLM-L6-v2`.

## Done on EC2

- Pulled `ghcr.io/open-webui/open-webui:v0.11.4-slim` (559 MB). Its migrations include `d4c1a8e37b62`, and `routers/auths.py` has `TRUSTED_ROLE`.
- Staged [`infra/ec2/open-webui/compose.yaml`](../../infra/ec2/open-webui/compose.yaml) as `/opt/ocs-open-webui/compose.yaml` (`docker compose config` passes). `/etc/ocs-open-webui/open-webui.env` holds a generated `WEBUI_SECRET_KEY` (mode 600), and `/var/lib/ocs-open-webui` is empty. **Not started.**
- Deployed `webui_auth` to `/opt/ocs-webui-auth`: a venv with FastAPI 0.165.2 and httpx 0.29.0, the env file with `OCS_ADMIN_UIDS` empty, and `ocs-webui-auth.service` enabled and `active`. Checks against `127.0.0.1:9101/check`: no cookie → 401. A garbage `jwt_python_flask` cookie → 401, which means Flask answered (not 502). `Authorization: Bearer sk-test` → 200.
- No swap was added: a local agent guard refuses swap-file setup commands. Open WebUI gets `mem_limit: 2g` instead.

## Not done

- Copying the data from Rig 1, starting Open WebUI on EC2, and switching Nginx over. NetBird SSH from the operator laptop started failing for both hosts partway through. The cached JWT was rejected (`unable to authenticate, attempted methods [none password]`), and a fresh sign-in failed with `invalid device code or no active auth flow`, even after `netbird down`/`up`.
