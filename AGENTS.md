# AGENTS.md

Instructions for coding agents (Claude Code, Codex, Cursor, Copilot, etc.) working in this repo. People are welcome to read it too.

## What this is

OCS Intelligence is a student-built, OpenAI-compatible coding API at `https://ai.opencodingsociety.com/v1`, served from donated GTX 1070 GPUs. A request goes EC2 Nginx → EC2 admission gateway (`gateway/`) → NetBird → rig orchestrator (`orchestrator/`) → a llama.cpp worker. Full picture: [`docs/architecture/overview.md`](./docs/architecture/overview.md).

## Where to look

| Need | Go to |
|---|---|
| Any doc | [`docs/docs.md`](./docs/docs.md), the index |
| What is deployed right now | [`docs/status.md`](./docs/status.md). Check its `last_verified` date. |
| Hosts, ports, paths | [`docs/reference/hosts.md`](./docs/reference/hosts.md) |
| Env vars | [`docs/reference/configuration.md`](./docs/reference/configuration.md) |
| Why something is the way it is | [`docs/decisions/`](./docs/decisions/decisions.md) |
| The mentor's plan we measure against | [`docs/sources/`](./docs/sources/sources.md) |

## Repo map

| Path | What | Runs on |
|---|---|---|
| `gateway/` | FastAPI admission gateway: auth, per-model wait line, proxy | EC2, `127.0.0.1:9100` |
| `orchestrator/` | FastAPI router: model → worker, injects worker key | GPU rig, `:9000` |
| `webui_auth/` | Open WebUI sign-in check (Nginx `auth_request` → Flask `/api/id` → trusted headers) and each student's API key for the pages profile (`/ocs/key`) ([0017](./docs/decisions/0017-open-webui-sign-in-with-ocs-accounts.md), [0018](./docs/decisions/0018-ocs-linked-litellm-keys.md)) | EC2, `127.0.0.1:9101` |
| `infra/ec2/`, `infra/rig/`, `infra/rig2/` | systemd units, env templates, Nginx site | copied to each host by hand |
| `infra/macmini/` | Mac mini autoinstall ISO builder ([guide](./docs/operations/flash-mac-minis.md)), and the Ansible playbook for the fleet and the head #0: desktop, monitoring, control node ([setup](./docs/operations/set-up-mac-minis.md)) | operator's laptop, or #0 |
| `infra/netbird/` | NetBird access policies (`acl.json`, `apply.py`) and the client container | the NetBird account, via its API |
| `benchmark/` | Speed benchmark + Pareto chart against the public API | your machine |
| `scripts/` | `demo.py` (live walkthrough), `ocs_ai_check.py` (end-to-end OCS AI check as a real account), `request.sh`, `check_docs.py`, `build_playbook.py`, `visuals/` (rig sheets + pipeline diagram → `docs/visuals/`) | your machine |
| `tests/` | Offline tests (no network, no GPU) | your machine |
| `docs/` | Documentation | — |
| `evidence/` | Dated, append-only proof: captures, results, weekly reports | — |

## Commands

```bash
uv sync                              # .venv with the dev group from pyproject.toml (uv.lock)
uv run pytest -q                     # all offline tests
python3 scripts/check_docs.py        # doc headers, links, index reachability (stdlib only)
uv run --group playbook scripts/build_playbook.py --all   # re-render playbook PDFs (needs pandoc)
python3 scripts/demo.py              # live API walkthrough (needs .env; stdlib only)
```

Local Python dependencies live in the root `pyproject.toml` and `uv.lock` ([decision 0010](./docs/decisions/0010-uv-for-local-dev.md)). Don't `pip install` into the system Python. If you add a dependency, use `uv add --group dev …` and commit `uv.lock`. The services still deploy from `gateway/requirements.txt` and `orchestrator/requirements.txt`; keep their version ranges in step with `pyproject.toml`.

Run both `pytest` and `check_docs.py` before you commit.

## Rules

- **Never commit secrets.** `.env` is gitignored. Env templates use `CHANGE_ME`. This repo is public.
- **Never commit Mac mini serial numbers**, in files or commit messages. They live only in the gitignored `infra/macmini/macminis.csv`. Turn on the guard once per clone: `git config core.hooksPath scripts/githooks` ([`no_serials.py`](./scripts/githooks/no_serials.py) blocks the commit).
- **You can't reach the live machines from here.** The rig and EC2 are reachable only over NetBird with browser SSO ([`docs/guides/netbird-access.md`](./docs/guides/netbird-access.md)). Don't claim a deployed state you haven't seen. Point to `docs/status.md` and its date.
- **Files in `infra/` mirror what's deployed.** If you change one, the change isn't live until an operator copies it to the host. Say so.
- **The gateway must run with `--workers 1`.** The wait line lives in process memory, so two workers would mean two separate lines.
- **Workers bind `127.0.0.1` only.** Only the orchestrator talks to them.

## Documentation rules

Full rules: [`docs/conventions.md`](./docs/conventions.md). The short version:

1. **One fact, one place.** Link to it, don't copy it. The table of canonical homes is in the conventions doc.
2. **Every doc under `docs/` has a header** with `status` (`draft | current | superseded`) and `last_verified: YYYY-MM-DD`. Only set `last_verified` to a date when you actually checked the content against the code or the live system. Reading the code counts for code-derived docs. It doesn't count for claims about live machines.
3. **Put new docs in the right folder:** how-to → `docs/guides/` or `docs/operations/`; a fact to look up → `docs/reference/`; how/why → `docs/architecture/`; X over Y → `docs/decisions/NNNN-*.md`; proof → `evidence/`; a sprint playbook → `evidence/sprintN/` in the [playbook format](./docs/conventions.md#playbooks). Copy a template from `docs/_templates/`.
4. **Link every new doc** from `docs/docs.md` or its folder index.
5. **Update docs in the same commit as the code change.**
6. **If you change something the blueprint specifies, write a decision record** with `status: proposed`. Don't mark decisions `accepted` yourself. An accepted decision that differs from the blueprint carries `blueprint_review: pending` until someone reviews it.
7. **Evidence files are never edited after they're committed.** Add a new dated file instead. Playbooks are the exception: an `in progress` playbook stays editable, and a `done` one can be corrected if needed. For new work, prefer to log it in [`evidence/pending-playbook.md`](./evidence/pending-playbook.md), under this week and a category ([how](./docs/conventions.md#pending-playbook-material)). The next playbook picks it up from there.
