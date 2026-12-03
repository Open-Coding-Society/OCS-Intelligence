---
date: 2026-12-02
---

# EC2 key service private staging

Ran the `cf20ba3` release on EC2 over NetBird. LiteLLM, PostgreSQL, the staging admission gateway, and the staging Nginx listener all bound to loopback. LiteLLM reported its database connected. The existing public API returned HTTP 200 and listed three models with the existing legacy credential.

## Private API checks

Called the staging `GET /v1/models` with two synthetic student keys and one synthetic legacy token. All three listed the three models. An anonymous request and a case-changed legacy token both returned 401.

Sent `POST /v1/chat/completions` with the prompt `Reply OK.` and `max_tokens: 12`. The streaming request used `stream_options.include_usage: true`.

| Synthetic alias | Model | Mode | HTTP | Input tokens | Output tokens |
|---|---|---|---:|---:|---:|
| `student-stage-a` | `qwen3.8:27b` | Blocking | 200 | 55 | 12 |
| `student-stage-b` | `bonsai2.5:27b` | Streaming | 200 | 55 | 12 |
| `legacy-stage-only` | `qwen3.6:35b-a3b` | Blocking | 200 | 13 | 12 |

The [operator usage query](../../docs/operations/api-keys.md#read-usage) returned one row with matching token counts for each alias. Blocking `student-stage-b` rejected that test key on its next model-list request. The synthetic legacy token still worked.

## Host checks

- Rig 1's orchestrator accepted a dedicated service credential alongside its existing credential and returned both model IDs. Workers A and B remained up.
- Rig 2 rejected the existing public credential and a synthetic student credential on its direct orchestrator endpoint.
- The scheduled-backup script produced a 359,037-byte PostgreSQL archive with mode `0600` on a RAM filesystem. `pg_restore --list` and systemd unit validation succeeded.

The public ingress remained on the existing gateway. Public cutover and persistent backups were pending verification of EC2 storage encryption.
