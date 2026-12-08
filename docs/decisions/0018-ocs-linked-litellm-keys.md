---
status: accepted
date: 2026-12-08
deciders: Yash Parikh (chose this option on 2026-12-04; accepted 2026-12-08 after review of the deployed system)
last_verified: 2026-12-08
---

# 0018. Students get their LiteLLM API key from their OCS account; Open WebUI moves to EC2 and stops issuing keys

## Context

Since [0015](./0015-student-keys-on-ec2.md), LiteLLM on EC2 issues individual student keys and records usage. An operator makes each key by hand ([key operations](../operations/api-keys.md)). The team wants keys made automatically and shown to students on their `pages` profile. The plan had been to use Open WebUI's own API keys for this and shut LiteLLM down. Open WebUI's API keys were turned on in its admin panel on 2026-12-04 (reported).

[0017](./0017-open-webui-sign-in-with-ocs-accounts.md) already checks OCS sign-in on EC2, through the `jwt_python_flask` cookie and Flask `/api/id`.

What each option can do, checked on 2026-12-04:

- **Open WebUI 0.11.3** (`open-webui/open-webui` source): the only way to create a key is `POST /api/v1/auths/api_key`, and it makes a key for the signed-in user. No route lets an admin or a service make a key for someone else. API calls aren't rate-limited per user. API requests go through Open WebUI's chat pipeline before they reach the model.
- **LiteLLM v1.112.0** (as deployed; [docs](https://docs.litellm.ai/docs/proxy/users)): `POST /key/generate` takes a `user_id`, per-key `rpm_limit`, `tpm_limit` and `max_parallel_requests`, and a list of `models`. Spend and usage are tracked per key and per user. With Open WebUI's `ENABLE_FORWARD_USER_INFO_HEADERS`, LiteLLM can credit Open WebUI chats to each Open WebUI user ([docs](https://docs.litellm.ai/docs/tutorials/openweb_ui)). Keys are stored hashed, so a key can only be shown when it's made.

## Options considered

1. **LiteLLM keys linked to OCS accounts.** A service on EC2 checks OCS sign-in, then creates or replaces the student's LiteLLM key. The `pages` profile shows it.
2. **Open WebUI keys replace LiteLLM.** One fewer service. But a service can't make keys for students, there are no per-student limits or API usage numbers, and coding-agent traffic would go through Open WebUI's pipeline (tool calls untested).

## Decision

We chose **option 1**. LiteLLM already does what's needed: a service can make keys for students, with per-student limits and usage, and plain OpenAI-compatible pass-through. Option 2 would mean rebuilding those or doing without them.

The plan:

- **Key endpoint** (built 2026-12-07, [`webui_auth/keys.py`](../../webui_auth/keys.py)). The 0017 sign-in check service answers `GET /ocs/key` and `POST /ocs/key/regenerate` on `ai.opencodingsociety.com`. It checks the OCS cookie with Flask, as for Open WebUI, and uses LiteLLM's master key, which stays on EC2. `GET` returns the student's key and makes one on the first visit, so nobody has to click anything. It also makes a new key if LiteLLM no longer accepts the stored one, for example after an operator deletes it. `regenerate` revokes the key and makes a new one, and only accepts requests whose `Origin` is the pages site. Keys get `user_id` `ocs:<uid>`, the alias `ocs-<uid>-<UTC time>`, and optional limits (`OCS_KEY_RPM_LIMIT`, `OCS_KEY_MAX_PARALLEL`). CORS allows only `https://pages.opencodingsociety.com`, with credentials.
- **Stored keys** (changed 2026-12-07; this first said "shown once"). The team wants the key to appear on the profile every time. LiteLLM only keeps hashes, so the service keeps each key in `/var/lib/ocs-webui-auth/keys.db`, readable only by the service. It sits on the same host as LiteLLM's master key, which can make any key anyway. Keys never go into URLs or logs.
- **`pages` profile card** (in the `pages_intelligence` fork). It shows the key (hidden until revealed) with a copy button, the base URL, the models and a regenerate button, plus a button that opens the chat site.
- **Open WebUI moves to EC2** under compose, with OCS sign-in (0017). Its model connection goes to LiteLLM on the same host. `ENABLE_FORWARD_USER_INFO_HEADERS` is turned on, so chats are counted per user. Its own API keys are turned off again, leaving one key system with one set of limits.
- **Keys already handed out by operators** keep working.

## Follow-up decisions (2026-12-08)

- **Per-user chat counting: yes.** LiteLLM now counts Open WebUI chats per signed-in user, taken from the `X-OpenWebUI-User-Email` header (`disable_end_user_cost_tracking: false`, `user_header_mappings`). This changes the earlier "no client-supplied user IDs" line in the [data policy](../security/data-policy.md), which now says what is stored.
- **Per-key limit:** 2 requests at once per profile key, with no per-minute cap ([ops](../operations/open-webui.md#student-keys)).
- **Backups:** nightly SQLite copies plus daily EBS snapshots kept for 7 days ([ops](../operations/open-webui.md#back-up)).

## Consequences

- Good: one account (OCS) for both the chat site and the API, and no operator step to get a key. Per-student limits and usage work for both.
- Good: on EC2, Open WebUI listens on `127.0.0.1` next to Nginx, so the trusted headers from 0017 can't be reached from the LAN or NetBird. After the move, the Rig 1 port 3000 firewall ([capture](../../evidence/captures/2026-12-04-open-webui-port-3000-lockdown.md)) and the `gateway-to-rigs` port 3000 rule are no longer needed.
- Bad / accepted trade-off: LiteLLM and its PostgreSQL stay, and so do their backups and upgrades. Student keys are stored in readable form on EC2 so the profile can show them; whoever holds root on EC2 can read them, as they can already read the LiteLLM master key.
- Bad: EC2 is an m5.large (2 vCPU, 8 GB) that already runs Nginx, LiteLLM, PostgreSQL and the gateway. Open WebUI's document (RAG) embedding runs on the CPU. Check the memory headroom before the move. If it's tight, turn RAG down or move to a larger instance.
- Follow-up work: per-student limit values; the key endpoint and its tests; the profile card; Open WebUI on EC2 (compose, copy the volume, cut Nginx over); the student docs ([api-keys](../operations/api-keys.md)).

## Differs from the blueprint?

No. It builds on 0015 (§3 quotas were deferred there; this adds the means to set them).
