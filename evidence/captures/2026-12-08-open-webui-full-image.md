---
date: 2026-12-08
---

# Open WebUI on EC2: full image in place; pages#2149 live

Follows [the switch-over capture](./2026-12-07-open-webui-ec2-cutover.md). Read over NetBird SSH to EC2.

## Image switch (started 2026-12-07 19:14 UTC)

- The detached job `owui-switch-full` ([compose file](../../infra/ec2/open-webui/compose.yaml)) pulled `ghcr.io/open-webui/open-webui:v0.11.4` and recreated the container with `mem_limit: 3g`. The container passed its health check, so the job deleted `v0.11.4-slim`. It ran from 19:14:11 to 19:14:55 UTC, and the rollback path wasn't needed. Log: `/root/owui-switch-full.log`.
- On 2026-12-08: `v0.11.4`, `Up 23 hours (healthy)`, 878.2 MiB of 3 GiB. The full image adds the local embedding model (document upload, RAG) and Whisper (voice input).
- Disk `/` (ext4, on `nvme0n1p1`): 48 GB, 41 GB used, 8 GB free (85%). Root volume `vol-0f97ec1bf53065f7b`, instance `i-0d65a8dac0bf08ed8`, `us-west-2b`.

## pages#2149

Merged. `https://pages.opencodingsociety.com/assets/js/projects/profile/ocs-ai.js` → 200. The served `assets/js/api/login-return.js` names `ai.opencodingsociety.com`, so the profile card and the sign-in return are both live.
