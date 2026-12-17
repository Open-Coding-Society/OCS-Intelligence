---
status: current
last_verified: 2026-10-23
---

# Decision log

Architecture decision records (ADRs): why we chose X over Y, so nobody has to argue it again from memory. Format based on [MADR](https://adr.github.io/madr/). Template: [`_templates/decision.md`](../_templates/decision.md).

| # | Decision | Status | Date | Differs from blueprint? |
|---|---|---|---|---|
| [0001](./0001-llama-cpp-over-vllm.md) | llama.cpp as the inference runtime, not vLLM | accepted | 2026-09-11 | no |
| [0002](./0002-sharded-27b-over-per-gpu-replicas.md) | One 27B model split across several GPUs, not one 7–8B copy per GPU | accepted ⚠️ blueprint review pending | 2026-09-28 | **yes** (§4, §5) |
| [0003](./0003-5-plus-2-gpu-split.md) | Split Rig 1 into 5-GPU and 2-GPU workers | accepted | 2026-09-17 | follows from 0002 |
| [0004](./0004-netbird-over-cloudflare-ngrok.md) | NetBird + EC2 relay for connectivity | accepted | 2026-09-16 | no |
| [0005](./0005-admission-queue-on-ec2.md) | The wait line lives on EC2, in process, with no Redis | accepted | 2026-09-18 | partly (§4 queue: yes; routing to replicas: n/a) |
| [0006](./0006-public-endpoint.md) | Serve the API on the public internet | accepted ⚠️ blueprint review pending | 2026-09-17 | **yes** (§7 scope lock) |
| [0007](./0007-sprints-over-fixed-weeks.md) | Track work in sprints, not fixed weeks | proposed | 2026-10-14 | **yes** (§7 schedule) |
| [0008](./0008-one-way-netbird-policies.md) | One-way, group-based NetBird policies instead of All ↔ All | proposed | 2026-10-15 | no (but §6 two-person review still owed) |
| [0009](./0009-rig2-moe-behind-open-webui.md) | Rig 2 serves a MoE model (Qwen3.6-35B-A3B), reached through the one Open WebUI | proposed | 2026-10-15 | **yes** (Rig 2 is dev/test; model plan is `qwen3.8:27b`) |
| [0010](./0010-uv-for-local-dev.md) | uv and a root `pyproject.toml` for local dev and tests, not `pip install` into the system Python | proposed | 2026-10-23 | no |
| [0011](./0011-autoinstall-sticks-for-mac-minis.md) | Flash the Mac minis with autoinstall USB sticks, not netboot or Clonezilla | proposed | 2026-10-27 | no |
| [0012](./0012-gateway-routes-rig2-with-stored-key.md) | The EC2 gateway routes `qwen3.6:35b-a3b` to Rig 2 with a key it stores, so students need one key | proposed | 2026-10-29 | **yes** (gateway has one rig; Rig 2 is dev/test) |
| [0013](./0013-ansible-baseline-with-ray-for-mac-minis.md) | One Ansible playbook sets up every Mac mini: Ray 2.60.0 on a uv-managed Python 3.12, Wi-Fi as the main link | proposed | 2026-11-12 | no |
| [0014](./0014-single-gpu-bonsai.md) | Serve Ternary Bonsai 2.5 27B on one GTX 1070 in lane B | proposed | 2026-11-30 | **yes** (§4, §5 model choice) |
| [0015](./0015-student-keys-on-ec2.md) | Manage student keys and usage with LiteLLM on EC2 | proposed | 2026-12-02 | **yes** (§3 quotas deferred) |
| [0016](./0016-wired-gigabit-for-the-mac-mini-cluster.md) | The Mac mini cluster runs over one 48-port gigabit switch, with Wi-Fi as the backup (reverses 0013's Wi-Fi-first) | proposed | 2026-12-03 | no |
| [0017](./0017-open-webui-sign-in-with-ocs-accounts.md) | Open WebUI signs people in with their OCS account: an Nginx check asks Flask, then passes trusted headers | accepted | 2026-12-08 | no |
| [0018](./0018-ocs-linked-litellm-keys.md) | Students get their LiteLLM key from their OCS account (pages profile); Open WebUI moves to EC2 and stops issuing keys | accepted | 2026-12-08 | no |
| [0019](./0019-mac-mini-model-in-the-public-api.md) | The Mac mini cluster serves `qwen3.5:4b` in the public API: one llama-server per worker behind an Nginx front door on #0 | proposed | 2026-12-17 | **yes** (serving plan is the GPU rigs) |

## Statuses

- **proposed:** written down but not agreed or built yet.
- **accepted:** agreed by the team and, where required, by the mentor.
- **rejected:** considered and turned down. Kept so it isn't proposed again without new evidence.
- **superseded:** replaced by a later decision (`superseded_by:`).

**Against the blueprint:** an accepted decision that differs from the blueprint and hasn't been reviewed against it yet carries `blueprint_review: pending` in its header and a ⚠️ in the table. Find them with `grep -l 'blueprint_review: pending' docs/decisions/`. Once reviewed, record the outcome in the decision and remove the flag, or supersede the decision.

## Adding a decision

1. Copy the template to `NNNN-short-title.md`, using the next number.
2. Start at `status: proposed`. Record who decided in `deciders:` when that's known. Leave it blank rather than guessing.
3. Add a row above.
4. Never delete or renumber a record. To change a decision, write a new one and mark the old one superseded.
