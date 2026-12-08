---
status: current
last_verified: 2026-09-18
---

# How to use the API

Call OCS Intelligence from curl or Python. The full list of endpoints and errors is in the [API reference](../reference/api.md). Real recorded responses are in [evidence](../../evidence/captures/2026-09-17-public-api-e2e.md).

## Before you start

Get your personal API key from your OCS profile: sign in at [pages.opencodingsociety.com](https://pages.opencodingsociety.com/profile), open **Profile**, and find the **OCS AI** card. The key is made for you the first time you open it. Select **Show** or **Copy key**, and put it in a local `.env` (gitignored). **Make a new key** replaces it, and the old key stops working. The same card has **Open OCS AI chat** for the browser chat at [ai.opencodingsociety.com](https://ai.opencodingsociety.com), which uses the same OCS sign-in. Guest accounts don't get a key. Keys an operator handed out before December 8 still work. The old shared key was revoked at the December 2 cutover.

```bash
cp .env.example .env      # then set OCS_API_KEY
set -a && source .env && set +a
```

Never paste the key into issues, PRs, chat logs, or code.

| Key | Who uses it | Where it lives |
|---|---|---|
| Student key (`OCS_API_KEY`) | Students calling the public API | Your local `.env` or editor settings |
| Worker key | Orchestrator → `llama-server` only | rig env files. Clients never see it. |

## Pick a model

- `bonsai2.5:27b` is the Worker B model in the deployment templates. Both Bonsai and `qwen3.8:27b` can emit `reasoning_content` before the answer. Give short prompts a `max_tokens` budget of 512 to allow room for both.
- Check the live IDs with `/v1/models` before configuring a client.

## curl

List models:

```bash
curl -sS "$OCS_BASE_URL/models" -H "Authorization: Bearer $OCS_API_KEY"
```

One completion:

```bash
curl -sS "$OCS_BASE_URL/chat/completions" \
  -H "Authorization: Bearer $OCS_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model": "bonsai2.5:27b",
       "messages": [{"role": "user", "content": "Reply with exactly: ping-ok"}],
       "max_tokens": 512}'
```

Add `"stream": true` and `curl -N` to stream tokens as Server-Sent Events.

The repo has two wrappers that read `.env` for you:

```bash
./scripts/request.sh "Explain recursion in one sentence."
./scripts/request.sh -m qwen3.8:27b --stream "Name two sorting algorithms."

python3 scripts/demo.py --pause     # guided live walkthrough of Bonsai and the wait line
python3 scripts/demo.py --quality   # also exercises qwen3.8:27b
```

## Python (OpenAI SDK)

The OpenAI Python SDK works with our base URL. This is the same client the [benchmark](../testing/benchmarks.md) uses.

```python
import os
from openai import OpenAI

client = OpenAI(base_url=os.environ["OCS_BASE_URL"], api_key=os.environ["OCS_API_KEY"])
reply = client.chat.completions.create(
    model="bonsai2.5:27b",
    messages=[{"role": "user", "content": "What is a binary search?"}],
    max_tokens=512,
)
print(reply.choices[0].message.content)
```

## When the class is busy

The GPUs can only run a few generations at once. Extra requests **wait in line** on EC2. The connection stays open, and streams may show `: queued` comments. If the line is full you get **429** with `Retry-After: 15`. Closing the request gives up your place. How the line works and its sizes: [gateway](../architecture/gateway.md#capacity-what-survive-concurrent-requests-actually-means).

## If something goes wrong

| Symptom | Likely cause | Fix |
|---|---|---|
| `401 Missing or invalid authorization` | No `Authorization: Bearer` header | Load `.env`, check the header |
| `401` or `403` with a key set | Invalid or blocked key | Check the value, then contact an operator |
| `404 model_not_found` | Typo in `model` | Use a name from `/v1/models` |
| `429 rate_limit_exceeded` | Line for that model is full | Wait 15 s and retry, or use the other model |
| Empty `content` with `finish_reason: length` | Budget used up by reasoning | Raise `max_tokens` |
| Long wait before the first token | You're in line, or a long 27B job is ahead of you | Wait. There's no queue timeout. |
| `502` / `503` | Rig or a worker is down | Check [status](../status.md) and tell an operator |
