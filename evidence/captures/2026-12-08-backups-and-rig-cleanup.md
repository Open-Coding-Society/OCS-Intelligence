---
date: 2026-12-08
---

# Backups, per-key limit, Rig 1 cleanup, NetBird rules

Follows [the disk grow](./2026-12-08-ec2-disk-grow.md). Done over NetBird SSH (EC2, Rig 1), the AWS CLI (`aws login`, us-west-2) and the NetBird API.

## Backups

- **EC2, nightly SQLite copies:** installed [`infra/ec2/backup/`](../../infra/ec2/backup/) as `/usr/local/sbin/ocs-sqlite-backup.sh`, `ocs-sqlite-backup.service` and `ocs-sqlite-backup.timer` (07:30 UTC, `Persistent=true`). The first run gave `ok open-webui`, `ok open-webui-vectors`, `ok student-keys` and wrote `/var/backups/ocs/`: `open-webui-20261208.db.gz` (710,059 B), `open-webui-vectors-20261208.db.gz` (69,563 B), `student-keys-20261208.db.gz` (1,062 B), `open-webui-uploads-20261208.tgz` (74,935 B). The next run is 2026-12-09 07:30 UTC.
- **AWS, daily EBS snapshots:** created the role `AWSDataLifecycleManagerDefaultRole` (`aws dlm create-default-role`) and tagged `vol-0f97ec1bf53065f7b` with `ocs-backup=daily`. Then created the lifecycle policy `policy-0f4a4a6f541f32da1` ("OCS EC2 root disk daily snapshot keep 7", ENABLED) from [`infra/aws/dlm-ec2-root-daily.json`](../../infra/aws/dlm-ec2-root-daily.json): every 24 h at 08:00 UTC, keep 7. The policy description allows only letters, numbers, spaces, `_` and `-`; the first try, with a comma and a colon, was refused.

## Per-key limit

`OCS_KEY_MAX_PARALLEL=2` in `/etc/ocs-webui-auth/webui-auth.env`, then `ocs-webui-auth` restarted. The 14 profile keys in `keys.db` at that point were updated with LiteLLM `POST /key/update` `{"max_parallel_requests": 2}` (14 × 200). There's no requests-per-minute cap.

## Open WebUI tidy-up (loopback admin path on EC2)

- `ENABLE_EVALUATION_ARENA_MODELS`: `True` → `False`. The model list is now `qwen3.8:27b`, `bonsai2.5:27b`, `qwen3.6:35b-a3b`.
- OpenAI connections: removed the disabled `http://100.75.127.192:9000/v1` (Rig 2 direct) and `https://ollama.com/v1`. The only connection left is `http://127.0.0.1:4000/v1` (enabled).

## Rig 1

`docker update --restart=no open-webui` and `docker stop open-webui` → `Exited (0)`. Then `ocs-open-webui-firewall.service` was disabled, its `DOCKER-USER` and `ip6tables INPUT` rules deleted (both chains now have no `ocs` rule), and the unit and script removed. Nothing listens on `:3000`. The `open-webui` volume is kept.

## NetBird

Through the API: `gateway-to-rigs` rule ports `['9000', '3000']` → `['9000']`, and policy `rigs-to-rigs` deleted. Afterwards the policies are `Default`, `SSH Access` ×3, `gateway-to-rigs`, `operators-to-macminis` and `outbound-only-to-infra`. `infra/netbird/apply.py check` reports no policy differences from [`acl.json`](../../infra/netbird/acl.json). Its only report is `outbound-only` membership: the dashboard has more operator machines than the file lists, which is expected.

## Check after all of it

`python3 scripts/ocs_ai_check.py` as `toby`: 13 PASS, including a public-API chat to each of `qwen3.8:27b` and `bonsai2.5:27b` (Rig 1) and `qwen3.6:35b-a3b` (Rig 2) through the gateway. After the Flask logout, `/ocs/key` returned 401.

## Not changed

LiteLLM per-user counting of Open WebUI chats. [`data-policy.md`](../../docs/security/data-policy.md) says the key service stores no client-supplied user IDs (`disable_end_user_cost_tracking: true`, from the 2026-12-02 key service work), and counting chats per user would mean storing exactly that. This is left for the team to decide.
