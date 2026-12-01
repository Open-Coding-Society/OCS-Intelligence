---
date: 2026-11-30
type: capture
---

# OCS coding agent client checks

Tested the public gateway using the student API key and disposable local Python projects. Each project started with a two-line `double(value)` function that incorrectly added one and a separate test expecting `double(3) == 6`.

| Client | Version | Result |
|---|---|---|
| VS Code Copilot harness | 1.148.0 | Installed the VSIX in a clean Linux profile, entered the student key, and selected OCS Bonsai. Copilot read the file, corrected it, ran the test after terminal approval, and reported `double test passed`. The turn took 7m 17s. |
| GitHub Copilot CLI | 1.0.117 | The launcher selected `bonsai2.5:27b`. Copilot read the source, applied a one-line fix after approval, and ran the test after shell approval. |
| Aider | 0.86.2 | The launcher selected `openai/bonsai2.5:27b`. Aider applied a search-and-replace edit. The test passed when run separately. The final launcher also started without Aider's unknown-model prompt. |

The first Copilot CLI tool call arrived about four minutes after submission. A separate request received queue keep-alives at 15 and 30 seconds while Bonsai was occupied.

The VS Code test used VS Code's in-memory SecretStorage backend because the test machine lacks a desktop keyring. An additional mock-server run through the same Copilot harness verified that fragmented function calls were assembled and the file and terminal results reached the endpoint in subsequent requests. The standalone GitHub Copilot app was unavailable on the test machine.

The offline checks covered authenticated discovery, rejected keys, missing models, streaming queue comments, fragmented tool calls, cancellation, and the prompt budget. The Python suite passed 60 tests and the extension suite passed 6 tests.
