---
status: current
last_verified: 2026-12-08
---

# Open WebUI and OCS sign-in on EC2

How to run, update, recover and roll back the chat site at `https://ai.opencodingsociety.com/`, and the service that checks OCS sign-in and hands out student API keys. Why it's built this way: [0017](../decisions/0017-open-webui-sign-in-with-ocs-accounts.md) (OCS sign-in) and [0018](../decisions/0018-ocs-linked-litellm-keys.md) (Open WebUI on EC2, keys on the profile). What's live: [status](../status.md). Ports and paths: [hosts](../reference/hosts.md). Settings: [configuration](../reference/configuration.md#open-webui-sign-in-check-and-student-keys-ec2-etcocs-webui-authwebui-authenv).

## How a request flows

- **Chat site (`/`):** EC2 Nginx asks `ocs-webui-auth` (`127.0.0.1:9101/check`), which asks Flask `/api/id` who the `jwt_python_flask` cookie belongs to. If the visitor isn't signed in, a page load goes to `pages.opencodingsociety.com/login?returnTo=…` and a script call gets 401. If they are, Nginx sets `X-OCS-Email/Name/Role/Groups` and passes the request to Open WebUI on `127.0.0.1:3000`, which trusts those headers. Nginx always replaces any copy of those headers that the client sent.
- **Student keys (`/ocs/key`):** the pages profile calls `GET /ocs/key` with the cookie. `ocs-webui-auth` checks it the same way, then returns, or makes, that student's LiteLLM key. `POST /ocs/key/regenerate` replaces it.
- **Models:** Open WebUI's only connection is LiteLLM on `127.0.0.1:4000` (the service key in its database). LiteLLM → admission gateway → rigs, as for the public API.

Who gets in: any OCS account except guests (Flask `limited`). Open WebUI admin is set by `OCS_ADMIN_UIDS` (currently `toby`); everyone else is `user`. The role is applied again at each sign-in.

## Where things are on EC2

| What | Where |
|---|---|
| Open WebUI compose file | `/opt/ocs-open-webui/compose.yaml` (repo: [`infra/ec2/open-webui/compose.yaml`](../../infra/ec2/open-webui/compose.yaml)) |
| Open WebUI secret | `/etc/ocs-open-webui/open-webui.env` (`WEBUI_SECRET_KEY`, 0600) |
| Open WebUI data (database, uploads, vector store, model cache) | `/var/lib/ocs-open-webui/` |
| Sign-in check and key service | `/opt/ocs-webui-auth/` (repo: [`webui_auth/`](../../webui_auth/)), `ocs-webui-auth.service` |
| Its settings and the LiteLLM master key | `/etc/ocs-webui-auth/webui-auth.env`, `/etc/ocs-webui-auth/litellm.env` (0600) |
| Each student's key | `/var/lib/ocs-webui-auth/keys.db` (readable only by the service) |
| Nginx site | `/etc/nginx/sites-available/llm-relay` (repo: [`infra/ec2/llm-relay-nginx.conf`](../../infra/ec2/llm-relay-nginx.conf)) |

## Check that it works

The full check, signed in as the test account in `.env` (`OCS_TEST_UID`, `OCS_TEST_PASSWORD`): `python3 scripts/ocs_ai_check.py`. It covers sign-in, the chat site, the models, the profile key, a chat on every model through the public API, and logout. Add `--no-chat` to skip the GPU calls.


```bash
curl -s -o /dev/null -w '%{http_code} %{redirect_url}\n' -H 'Accept: text/html' https://ai.opencodingsociety.com/   # 302 to pages login
curl -s -w ' %{http_code}\n' https://ai.opencodingsociety.com/ocs/key                                            # {"error":...} 401
```

On EC2: `docker ps --filter name=open-webui` (should be `healthy`), `systemctl is-active ocs-webui-auth`, and `journalctl -u ocs-webui-auth -n 20`.

## Update Open WebUI

1. Change the pinned tag in `infra/ec2/open-webui/compose.yaml` and commit it. Read the release notes first: an upgrade migrates the database, and there's no going back without a backup.
2. On EC2, back up the data, then pull and restart:

   ```bash
   cd /opt/ocs-open-webui
   docker compose stop
   tar czf /root/ocs-open-webui-$(date +%Y%m%d).tgz -C /var/lib/ocs-open-webui --exclude=./cache .
   # copy the new compose.yaml here
   docker compose pull && docker compose up -d
   ```

3. Wait for `healthy`, then sign in through the site and check that the model list has the three OCS models.

Settings stored in the database (connections, the arena switch, RAG) aren't in the compose file. Change them in Admin → Settings as an admin.

## Update the sign-in check and key service

Copy `webui_auth/` to `/opt/ocs-webui-auth/` (keep `.venv`), and run `pip install -r webui_auth/requirements.txt` in that venv if the requirements changed. Then `systemctl restart ocs-webui-auth`. A restart clears the 60 s sign-in cache, which is harmless.

## Admin access when OCS sign-in is broken

Both routes need root SSH to EC2 over NetBird.

- **Flask is fine, but the admin list is wrong:** fix `OCS_ADMIN_UIDS` in `/etc/ocs-webui-auth/webui-auth.env` and `systemctl restart ocs-webui-auth`. The new role applies when that person next signs in.
- **Act as an admin without a browser:** from the EC2 shell, call Open WebUI on loopback with the identity headers yourself. Only someone on EC2 can do this, because Open WebUI listens only on `127.0.0.1`:

  ```bash
  curl -s -X POST http://127.0.0.1:3000/api/v1/auths/signin -H 'Content-Type: application/json' \
       -H 'X-OCS-Email: toby@users.ai.opencodingsociety.com' -H 'X-OCS-Role: admin' -d '{"email":"","password":""}'
  ```

  Use the `token` from the answer as `Authorization: Bearer …` for admin API calls. On 2026-12-08 the arena model was turned off this way (`POST /api/v1/evaluations/config`).
- **Flask or OCS sign-in is down for a long time:** remove the `WEBUI_AUTH_TRUSTED_*` lines and `ENABLE_LOGIN_FORM` from the compose file, then `docker compose up -d`. The password form comes back, and the two old admin accounts kept from Rig 1 can sign in with their old passwords. Point Nginx `/` straight at `127.0.0.1:3000` without `auth_request` only while you're doing this, and put both back afterwards.

## Student keys

- They're made automatically on the first visit to `/profile`. The alias is `ocs-<uid>-<UTC time>` and the LiteLLM `user_id` is `ocs:<uid>`, so they show up in the LiteLLM admin site ([key operations](./api-keys.md)).
- To revoke one student's key, delete it in LiteLLM. Their next profile visit makes a new one. To block a student, block them in Flask: a guest or deactivated account gets no key and no chat.
- Per-key limits: since 2026-12-08 every profile key may run **2 requests at once** (`OCS_KEY_MAX_PARALLEL=2`), so one student's agent can't fill the gateway's wait line. There's no requests-per-minute cap. A change applies to keys made after it. Apply it to existing keys with LiteLLM `POST /key/update` (`{"key": …, "max_parallel_requests": N}`) for each key in `keys.db`.

## Roll back

There's no Rig 1 fallback any more: the old Open WebUI there was stopped on 2026-12-08 (its volume `open-webui` is kept as an archive), and NetBird no longer lets EC2 reach Rig 1's port 3000. To undo a bad change on EC2, restore from [the backups](#back-up): the nightly SQLite copies for the data, or a daily EBS snapshot for the whole disk. The Nginx site before OCS sign-in is still at `/etc/nginx/sites-available/llm-relay.bak-20261207`, for reference.

## Back up

Two layers, since 2026-12-08 ([evidence](../../evidence/captures/2026-12-08-backups-and-rig-cleanup.md)):

- **Nightly SQLite copies, 07:30 UTC** (`ocs-sqlite-backup.timer`, [`infra/ec2/backup/`](../../infra/ec2/backup/)): Open WebUI's `webui.db`, its vector store and `keys.db`, copied live with SQLite's backup API and gzipped, plus Open WebUI's uploaded files. They go to `/var/backups/ocs/` (root only) and are kept 7 days. Run one now with `systemctl start ocs-sqlite-backup`.
- **Daily EBS snapshot, 08:00 UTC, keep 7**: AWS Data Lifecycle Manager policy `policy-0f4a4a6f541f32da1` ([`infra/aws/dlm-ec2-root-daily.json`](../../infra/aws/dlm-ec2-root-daily.json)) snapshots every volume tagged `ocs-backup=daily`, which is the EC2 root disk. That carries the SQLite copies off the machine, along with LiteLLM's PostgreSQL, the configs and the secrets.

To restore one database: stop its service (`docker compose stop` in `/opt/ocs-open-webui`, or `systemctl stop ocs-webui-auth`), `gunzip -c /var/backups/ocs/<name>-<date>.db.gz > <path>`, and start it again. To restore everything: in AWS, make a volume from a snapshot and swap it in as the root volume (the instance has to be stopped).
