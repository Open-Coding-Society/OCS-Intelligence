# OCS-Intelligence

Free, student-built AI coding help for the Open Coding Society, served from donated GTX 1070 GPUs at `https://ai.opencodingsociety.com`.

Students use OpenAI-compatible clients to call `/v1`. An admission gateway on EC2 holds extra requests in a fair wait line, so the GPUs only run what they can actually serve. Open WebUI stays at `/`, with models from both rigs in one dropdown.

```text
API client ─HTTPS─▶ EC2 Nginx ─▶ admission gateway ─NetBird─▶ rig orchestrator ─▶ llama.cpp workers (GTX 1070s)
```

## Documentation

**Start at [`docs/docs.md`](./docs/docs.md).** Common entry points:

- [Getting started](./docs/guides/getting-started.md): for new team members
- [Coding with OCS](./docs/guides/coding-with-ocs.md) in VS Code or a terminal
- [Using the API](./docs/guides/using-the-api.md) with curl or Python
- [Architecture overview](./docs/architecture/overview.md): how it all fits together
- [Status](./docs/status.md): what's running right now
- [Decisions](./docs/decisions/decisions.md): why it's built this way
- [Conventions](./docs/conventions.md): how to write and add docs

Coding agents: read [`AGENTS.md`](./AGENTS.md).

## Quick start

```bash
cp .env.example .env                 # set OCS_API_KEY (ask an operator; .env is gitignored)
python3 scripts/demo.py --pause      # live walkthrough: health, auth, a completion, the wait line
./scripts/request.sh "Explain recursion in one sentence."
```

See the [API reference](./docs/reference/api.md#models) for model IDs and [status](./docs/status.md) for the live deployment.

## Repo layout

| Path | What |
|---|---|
| [`gateway/`](./gateway/) | EC2 admission gateway (FastAPI) |
| [`orchestrator/`](./orchestrator/) | Rig-side model router (FastAPI) |
| [`infra/`](./infra/) | systemd units, env templates, and the Nginx site for [`ec2/`](./infra/ec2/) and [`rig/`](./infra/rig/); NetBird access policies in [`netbird/`](./infra/netbird/) |
| [`benchmark/`](./benchmark/) | Speed benchmark and Pareto chart ([guide](./docs/testing/benchmarks.md)) |
| [`scripts/`](./scripts/) | `demo.py`, `request.sh`, `check_docs.py` |
| [`tests/`](./tests/) | Offline tests: `uv run pytest -q` |
| [`docs/`](./docs/docs.md) | Documentation |
| [`evidence/`](./evidence/evidence.md) | Dated, append-only proof: captures, benchmark runs, weekly reports |
