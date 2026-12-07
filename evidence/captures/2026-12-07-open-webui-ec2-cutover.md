---
date: 2026-12-07
---

# Open WebUI moved to EC2, behind OCS sign-in

Follows [the staging capture](./2026-12-07-open-webui-ec2-staging.md). Decisions: [0017](../../docs/decisions/0017-open-webui-sign-in-with-ocs-accounts.md) and [0018](../../docs/decisions/0018-ocs-linked-litellm-keys.md). Done over NetBird SSH to EC2 and Rig 1.

## Data

- On Rig 1, a consistent copy of `webui.db` was taken with SQLite's backup API inside the container. It was packed with `vector_db/` and `uploads/` (empty), leaving out the 1.1 GB cache: 591,869 bytes, sha256 `540c8adf…3b9e`. The package went rig → laptop → EC2 as base64 over the SSH sessions, and the checksum matched at each end. It was unpacked into `/var/lib/ocs-open-webui`.
- Two settings were changed in the copied database before the first start. `openai.api_base_urls[0]` went from `https://ai.opencodingsociety.com/v1` to `http://127.0.0.1:4000/v1` (LiteLLM on the same host; same service key). `auth.enable_api_keys` went from `true` to `false`.
- On first start, Open WebUI `v0.11.4-slim` upgraded the database from the 0.11.3 head (`d4c1a8e37b62`) without errors. The container reports healthy and uses 276 MiB.
- The 7 old users (2 admins) and 47 chats are kept. Their addresses are Gmail, so OCS sign-in (`<uid>@users.ai.opencodingsociety.com`) makes new accounts. The old accounts stay as the backup way in if OCS sign-in is turned off.

## Tests before the switch

- **On a private Nginx test site on EC2** (`127.0.0.1:8088`, with a header-echo server standing in for Open WebUI):
  - a page load with no cookie → 302 to `pages.opencodingsociety.com/login?returnTo=…`
  - a script call with no cookie → 401
  - forged `X-OCS-*` headers with no cookie → 401
  - a garbage cookie plus a forged header → 401
  - `Bearer sk-test` plus forged `X-OCS-Email`/`X-OCS-Role` → reached the upstream with **no** `X-OCS-*` headers (Nginx stripped them)
  - Open WebUI's own JWT as a Bearer token, with no cookie → 401

  The test site and the echo server were removed afterwards.
- **Against Open WebUI on `127.0.0.1:3000`, with a throwaway identity:**
  - trusted-header sign-in → 200, role `user`
  - a different identity header on the same session → 401
  - creating an API key → 403 (keys are off)
  - The model list was empty at first: 0.11.4 hides unregistered models from non-admins (`reason=model_unregistered`), and no models are registered. `BYPASS_MODEL_ACCESS_CONTROL=true` was added to the compose file. After that, the list showed `qwen3.8:27b`, `bonsai2.5:27b`, `qwen3.6:35b-a3b` (plus Open WebUI's `arena-model`), and a chat to `qwen3.8:27b` → 200.

  The test account was deleted afterwards.

## Switch

`/etc/nginx/sites-available/llm-relay` was backed up as `llm-relay.bak-20261207` and replaced with [`infra/ec2/llm-relay-nginx.conf`](../../infra/ec2/llm-relay-nginx.conf). The live file had matched the repo copy from before the 0017 edit (same md5). The new file has `/` → `127.0.0.1:3000` plus the OCS check. `nginx -t` passed, then reload. Public checks right after:

| Request | Result |
|---|---|
| `GET /` with `Accept: text/html`, no cookie | 302 → `https://pages.opencodingsociety.com/login?returnTo=https%3A%2F%2Fai.opencodingsociety.com%2F` |
| `GET /api/models`, no cookie | 401 |
| `GET /api/v1/auths/` with forged `X-OCS-Email`/`X-OCS-Role` | 401 |
| `GET /healthz` | 200 |
| `GET /v1/models`, no key | 401 (LiteLLM route unchanged) |

Not yet tested: a real OCS browser sign-in. The local `toby` password from the dev `.env` was refused by production Flask (401).

## Rollback

`cp -a /etc/nginx/sites-available/llm-relay.bak-20261207 /etc/nginx/sites-available/llm-relay && nginx -t && systemctl reload nginx`. That restores `/` → Rig 1's Open WebUI, which is still running and unchanged.
