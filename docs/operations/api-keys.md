---
status: draft
last_verified: 2026-12-03
---

# Student API keys and usage

All public API callers use a LiteLLM virtual key. Since 2026-12-08, students get theirs automatically on their OCS profile ([how](./open-webui.md#student-keys)). The manual steps below are for keys outside OCS accounts. See [deployment status](../status.md) for the live configuration.

## Operator access

Open the [LiteLLM sign-in page](https://ai2.opencodingsociety.com/ui/login/). Sign in as `admin` with the value of `LITELLM_MASTER_KEY` in the root-only `/etc/ocs-key-service/.env` on EC2. Keep the master key private. The dashboard's management requests require LiteLLM admin credentials. [LiteLLM sign-in](https://docs.litellm.ai/docs/proxy/ui)

For fallback access, open a tunnel from an authorized NetBird peer. Run the first command for a native client or the second for the repo's host-network Docker client.

```bash
netbird ssh --no-browser -L 127.0.0.1:14000:127.0.0.1:4000 root@ip-172-31-42-43.netbird.cloud
docker exec -it netbird-client netbird ssh --no-browser -L 127.0.0.1:14000:127.0.0.1:4000 root@ip-172-31-42-43.netbird.cloud
```

Approve the NetBird sign-in, keep the terminal open, and visit [the dashboard on localhost](http://127.0.0.1:14000/ui). The EC2 NetBird SSH server must have local port forwarding enabled. Operators can also call the management API from the EC2 shell at `http://127.0.0.1:4000`. [NetBird SSH forwarding](https://docs.netbird.io/manage/peers/ssh) · [LiteLLM key management](https://docs.litellm.ai/docs/proxy/virtual_keys)

For shell use, this Bash function passes the master key to curl through standard input.

```bash
admin_api() {
    local master
    master=$(sed -n 's/^LITELLM_MASTER_KEY=//p' /etc/ocs-key-service/.env)
    [ -n "$master" ] || return 1
    printf 'header = "Authorization: Bearer %s"\n' "$master" |
        curl --fail-with-body -sS --config - "$@"
}
```

## Issue and replace keys

1. In **Virtual Keys**, create a key with a unique opaque alias such as `student-017`. Keep the alias-to-student assignment in the school's private records. Leave request, token, and spend limits unset. For Open WebUI's public API connection, use a dedicated key with a service alias such as `service-openwebui`.
2. Reveal the key when it is created and give it to the student privately with the [API setup guide](../guides/using-the-api.md). Have them verify `/v1/models` from their own client.
3. For a lost or compromised individual key, issue a replacement with a new alias such as `student-017-v2`. Block the previous individual key in LiteLLM to retain its reporting history. Confirm the new key works and that the blocked key is rejected. For a compromised key, block it as soon as the compromise is reported.

To issue a key from a root Bash shell on EC2, replace the example alias and run the following in a private terminal. It requires `curl` and `jq` and prints the new student key.

```bash
(
    set -e -o pipefail
    student_alias='student-017'
    master=$(sed -n 's/^LITELLM_MASTER_KEY=//p' /etc/ocs-key-service/.env)
    : "${master:?LiteLLM master key is missing}"

    printf 'header = "Authorization: Bearer %s"\n' "$master" |
        curl -fsS --config - http://127.0.0.1:4000/key/generate \
            -H 'Content-Type: application/json' \
            --data "$(jq -nc --arg alias "$student_alias" '{key_alias: $alias}')" |
        jq -er '.key'
)
```

## Read usage

In the LiteLLM UI, open **Logs**, set the date range, and filter by key alias and model. The per-request view shows input and output tokens. Reports count recorded chat requests. The model catalog, invalid keys, and some failed or interrupted requests are outside those counts. Detailed error records are disabled because provider error messages can contain request content. A completed stream uses the worker's reported usage when available. LiteLLM may estimate counts when that data is missing. The dollar totals are zero for the local models. Usage is flushed asynchronously to PostgreSQL. [LiteLLM Logs](https://docs.litellm.ai/docs/proxy/ui_logs) · [Usage reports](https://docs.litellm.ai/docs/proxy/cost_tracking)

For an all-key comparison, run this read-only query on EC2. It reports the past seven days by key and public model and reports only rows retained in the request log.

```bash
cd /etc/ocs-key-service
docker compose exec -T postgres psql -X -U postgres -d ocs_litellm <<'SQL'
SELECT metadata->>'user_api_key_alias' AS key_alias,
       COALESCE(NULLIF(model_group, ''), model) AS model_id,
       COUNT(*) AS recorded_requests,
       SUM(prompt_tokens) AS input_tokens,
       SUM(completion_tokens) AS output_tokens
FROM "LiteLLM_SpendLogs"
WHERE "startTime" >= (NOW() AT TIME ZONE 'UTC') - INTERVAL '7 days'
  AND metadata->>'user_api_key_alias' IS NOT NULL
GROUP BY 1, 2
ORDER BY 1, 2;
SQL
```

## Back up and restore

The nightly timer stores each PostgreSQL dump and protected `.env` under `/var/lib/ocs-key-service-backups/`. It retains seven days of bundles. Keep the database and this directory on encrypted EBS and include the volume in the host's recovery backups. The key service removes detailed database request logs after 30 days on its daily cleanup cycle. Daily aggregate usage and key records are separate from the detailed log.

Run an on-demand backup with `systemctl start ocs-key-service-backup.service`. Check the timer and exit status with `systemctl list-timers ocs-key-service-backup.timer` and `systemctl status ocs-key-service-backup.service`. Record any newly blocked individual keys in the private operator log so revocations can be replayed after a restore.

Rehearse the following on an isolated replacement instance. Use the same pinned configuration and an empty PostgreSQL volume. Restore `.env` with mode `0600`, then run the database restore before starting LiteLLM.

```bash
cd /etc/ocs-key-service
install -m 0600 "$backup/.env" .env
python3 configure.py init
docker compose up -d --wait postgres
docker compose exec -T postgres pg_restore -U postgres --role=ocs_litellm \
    --dbname=ocs_litellm --no-owner --no-privileges --single-transaction \
    < "$backup/database.dump"
docker compose up -d --wait
```

Reconcile keys issued or blocked after the snapshot before routing traffic. Verify an active key and a blocked key, and check their aliases in historical usage.
