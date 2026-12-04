---
status: current
last_verified: 2026-12-03
---

# Coding with OCS

Use OCS Bonsai to explain code, make edits, and help with tests. Get the **student API key** from an OCS operator. Use a scratch project or public code because the assistant sends your prompt and relevant workspace context to OCS. See the [data policy](../security/data-policy.md).

## Copilot Chat in VS Code

1. Use VS Code 1.148 or newer and open a trusted local project folder.
2. [Download the OCS Intelligence extension](https://github.com/Open-Coding-Society/OCS-Intelligence/releases/download/coding-agents-v0.1.0/ocs-intelligence-0.1.0.vsix). In the Extensions view, open the **…** menu and choose **Install from VSIX…**.
3. Open the Command Palette, run **OCS Intelligence: Connect**, and enter the student API key.
4. Open Copilot Chat. Select the **Copilot** harness and an OCS model in the model picker. Extension v0.2.0 offers **OCS Bonsai**, **OCS Qwen 3.8 27B**, and **OCS Qwen 3.6 35B-A3B** for text chat and coding. Ask it to explain a file, or ask it to make a small edit and review the proposed changes.

If you connected your key and the models are missing from the picker, open Settings, search for `@id:chat.agentHost.byokModels.enabled`, and enable the setting. Use **Chat: Manage Language Models** to check whether the OCS models are visible in the picker.

Run **OCS Intelligence: Connect** again to replace the key or **OCS Intelligence: Remove API Key** to disconnect. If an organization manages your VS Code, it may control whether you can add model providers. [VS Code model providers](https://code.visualstudio.com/docs/agent-customization/model-providers)

In WSL, SSH, or Dev Containers, install version 0.2.1 or newer inside the remote workspace so the extension runs where Copilot resolves its models. To use a locally built package, run **Extensions: Install from VSIX…** from the remote VS Code window. The terminal launcher also works inside the remote environment. [VS Code extension hosts](https://code.visualstudio.com/api/advanced-topics/extension-host)

## Terminal

Install Python 3.10 or newer and [GitHub Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/set-up-copilot-cli/install-copilot-cli) or [Aider](https://aider.chat/docs/install.html). Get the launcher from the [coding agents release](https://github.com/Open-Coding-Society/OCS-Intelligence/releases/tag/coding-agents-v0.1.0) by cloning the tagged source once.

```bash
git clone --branch coding-agents-v0.1.0 https://github.com/Open-Coding-Society/OCS-Intelligence.git
```

Open a terminal in the project you want to work on. Replace `/path/to/OCS-Intelligence` with the path to the checkout you just made.

```bash
python3 /path/to/OCS-Intelligence/scripts/agent.py copilot
python3 /path/to/OCS-Intelligence/scripts/agent.py aider
```

On Windows PowerShell, use `py` and give it the Windows path to `scripts\agent.py`. The launcher checks your existing `OCS_API_KEY` environment variable or prompts you privately for the key. Try asking Copilot to read a file and propose a change. In Aider, use `/add filename.py` to choose a file before asking for an edit. Review changes with `git diff`.

The first reply can take several minutes while Bonsai reads the project context and tool descriptions. If OCS reports that the queue is full, wait for the suggested time before retrying. For model availability and API troubleshooting, see [Using the API](./using-the-api.md).

See the [client verification results](../../evidence/captures/2026-11-30-coding-agent-clients.md) for tested versions.

## Build the VS Code package

From the project's `clients/vscode` directory, run `npm ci`, `npm test`, and `npm run package`. This creates a versioned `.vsix`. Install it into a clean VS Code profile and verify that the Copilot harness can read a file, edit it, and run a test through OCS before attaching it to a GitHub release.
