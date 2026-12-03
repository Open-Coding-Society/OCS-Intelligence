---
status: draft
last_verified: 2026-12-02
---

# Student API keys and usage

These procedures apply after the [EC2 key service cutover](./deploy-ec2.md). See [deployment status](../status.md) for the live configuration.

## Operator access

From an authorized NetBird peer, forward a local port to LiteLLM on EC2. If local forwarding is already enabled on the EC2 NetBird server, run `netbird ssh -L 14000:127.0.0.1:4000 root@ip-172-31-42-43.netbird.cloud` and open `http://127.0.0.1:14000/ui`. Sign in as `admin` with the master key from the protected EC2 configuration. Operators can also call the management API on `http://127.0.0.1:4000` directly from the EC2 shell. [NetBird SSH forwarding](https://docs.netbird.io/manage/peers/ssh) · [LiteLLM key management](https://docs.litellm.ai/docs/proxy/virtual_keys)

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

To issue a key from the EC2 shell, use the function above in a private terminal. The response contains the new secret.

```bash
admin_api http://127.0.0.1:4000/key/generate \
    -H 'Content-Type: application/json' \
    --data '{"key_alias":"student-017"}'
```

## Preserve legacy keys

Before switching Nginx, inventory every distinct bearer value in the old EC2 gateway's `PUBLIC_API_KEYS`. In LiteLLM, issue a separate key for each value. Use a distinct alias such as `legacy-001` and leave expiration unset. For each pair run this on EC2 and enter the two values at the hidden prompts.

```bash
python3 /etc/ocs-key-service/configure.py add-legacy
```

The map matches the original token case exactly and is readable only by root. Reload Nginx after validating the configuration. Keep these mappings and their backing keys active indefinitely. Clients continue sending their existing values. An old key shared by several people has one reporting alias.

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

The nightly timer stores each PostgreSQL dump, protected `.env`, and matching legacy map under `/var/lib/ocs-key-service-backups/`. It retains seven days of bundles. Keep the database and this directory on encrypted EBS and include the volume in the host's recovery backups. The key service removes detailed database request logs after 30 days on its daily cleanup cycle. Daily aggregate usage and key records are separate from the detailed log.

Run an on-demand backup with `systemctl start ocs-key-service-backup.service`. Check the timer and exit status with `systemctl list-timers ocs-key-service-backup.timer` and `systemctl status ocs-key-service-backup.service`. Record any newly blocked individual keys in the private operator log so revocations can be replayed after a restore.

Rehearse the following on an isolated replacement instance. Use the same pinned configuration and an empty PostgreSQL volume. Restore the protected files with mode `0600`, then run the database restore before starting LiteLLM.

```bash
cd /etc/ocs-key-service
install -m 0600 "$backup/.env" .env
install -m 0600 "$backup/nginx-legacy.map" nginx-legacy.map
python3 configure.py init
docker compose up -d --wait postgres
docker compose exec -T postgres pg_restore -U postgres --role=ocs_litellm \
    --dbname=ocs_litellm --no-owner --no-privileges --single-transaction \
    < "$backup/database.dump"
docker compose up -d --wait
```

Reconcile keys issued or blocked after the snapshot before routing traffic. Verify both an existing individual key and every legacy value, and check their aliases in historical usage.
