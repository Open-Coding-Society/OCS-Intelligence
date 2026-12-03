---
status: draft
last_verified: 2026-09-29
---

# Threat model

What we protect, from whom, what's in place, and what's missing. Built from the code, the [Nginx config](../../infra/ec2/llm-relay-nginx.conf), and blueprint §10. The blueprint's stance: design as if every input is hostile and the model itself can't be trusted.

> **Draft:** no red-team exercise has been run. The table describes the repository configuration for the [key service cutover](../operations/deploy-ec2.md). See [status](../status.md) for live verification.

## What we protect

| Asset | Why it matters |
|---|---|
| GPU capacity | One abuser can starve a class |
| Student key, worker key | Access to the service. The worker key opens the raw workers. |
| Rig and EC2 hosts | Root on either host means the whole service |
| Prompts and responses | May contain student work. Must not leak or pile up in logs. |
| The school network's trust | Getting flagged or abused could end the project |

## Entry points

| Entry | Exposure | Auth |
|---|---|---|
| `https://ai.opencodingsociety.com/v1/*` | **Public internet** ([0006](../decisions/0006-public-endpoint.md)) | Individual or legacy Bearer key, checked by the EC2 key service |
| `https://ai.opencodingsociety.com/` (Open WebUI) | Public internet | Open WebUI accounts |
| Rig `:9000` (orchestrator) | EC2 and `outbound-only` operator peers ([policies](../architecture/network.md#access-policies)) | Private integration credentials |
| Rig `:3000` (Open WebUI) | EC2 and `outbound-only` operator peers | Open WebUI accounts |
| Rig 2 `:9000` (orchestrator) | EC2, Rig 1 (Open WebUI), and `outbound-only` operator peers | Private integration credentials |
| EC2 key management and reports | EC2 loopback | LiteLLM operator authentication |
| SSH on both hosts | NetBird peers only | NetBird SSO |

## Controls vs blueprint §10

| Risk | Blueprint control | Repository controls | Gap |
|---|---|---|---|
| Strangers getting in | Per-user keys, TLS, firewall allow-list | TLS, individual credentials with revocation, and verification before queueing. | Each legacy key is still valid at the public edge. Users who share it have the same reporting identity. |
| One user hogging everything | Limits on tokens, context, request rate, queue size | Per-model wait line: 1+4 (A), 2+4 (B), then 429 | **No `max_tokens` cap**: one long 27B job holds the only quality slot. **No per-user or per-IP rate limit.** The deck (slide 29) lists "per-IP rate limiting at NGINX", but the repo copy of the config has no `limit_req`. One retry loop can fill both lanes. |
| Skipping the wait line | — | Gateway on `127.0.0.1` only | Since 2026-10-15, NetBird policies limit rig `:9000` to EC2 and `outbound-only` operator peers ([decision 0008](../decisions/0008-one-way-netbird-policies.md)), so only operators can bypass the line. Open WebUI's calls to Rig 1's models go through the line, but its **calls to Rig 2's model skip it**. Only Rig 2's 2 llama-server slots and the orchestrator's 16-request cap limit them. |
| Misconfiguration opening access | — | Admission startup requires distinct service credentials. An empty rig allowlist rejects requests. | Deployment must put the matching private keys on the correct hosts. See [configuration](../reference/configuration.md). |
| Secrets leaking | No secrets in prompts; scan outputs; don't log prompts | Keys only in `0600` env files and gitignored `.env`. The orchestrator swaps in the worker key, so clients never see it. | No output scanning. Prompt logging not verified ([data policy](./data-policy.md)). |
| Sneaky instructions (prompt injection) | Model has no tools or actions; fixed system rules | The model has no tools. Text in, text out. | No fixed system prompt. No jailbreak test suite. |
| Poisoned software | File hashes, pinned versions, approved model sources | Models symlinked to known Ollama blob hashes ([hosts](../reference/hosts.md#model-files)). Rig 2's GGUF checked against Hugging Face's SHA-256. llama.cpp commit recorded. | Python deps use ranges, not pins. No release checklist. |
| Data piling up | Metadata-only logs, short retention, deletion procedure | LiteLLM limits [detailed usage retention](../operations/api-keys.md#back-up-and-restore). | See [data policy](./data-policy.md) for the other logging surfaces. |
| Dangerous code suggestions | Warning labels; nowhere to run code | Nothing executes model output | No safe-use notice published |

## Priority fixes

Suggested order. Each needs an issue and evidence when it's done.

1. ~~Firewall rig `:9000` (and `:3000`) to the EC2 NetBird IP only.~~ Done with NetBird policies on 2026-10-15, except that `outbound-only` operator peers can still reach them ([decision 0008](../decisions/0008-one-way-netbird-policies.md)).
2. Verify private service credentials and fail-closed behavior at cutover.
3. Add a `max_tokens` cap at the gateway.
4. Review separate per-student quotas after observing pilot usage.
5. Per-IP `limit_req` in Nginx, or confirm where the deck's rate limiting lives.
6. Give Open WebUI a dedicated API integration key at cutover.
7. Put a router with a wait line in front of Rig 2, so Open WebUI's Rig 2 chats are admission-controlled too.
8. Run the RED TEAM drill ([test plan](../testing/test-plan.md)).
