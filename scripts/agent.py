#!/usr/bin/env python3
"""Launch a coding assistant with the OCS Intelligence model."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import shutil
import subprocess
import sys
import warnings
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

PROFILE = Path(__file__).resolve().parents[1] / "clients/vscode/profile.json"
INSTALL = {
    "copilot": "https://docs.github.com/en/copilot/how-tos/copilot-cli/set-up-copilot-cli/install-copilot-cli",
    "aider": "https://aider.chat/docs/install.html",
}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def validate_key(profile: dict, key: str) -> None:
    request = Request(
        f"{profile['baseUrl']}/models", headers={"Authorization": f"Bearer {key}"}
    )
    try:
        with build_opener(NoRedirect).open(request, timeout=20) as response:
            models = json.load(response)["data"]
        available = {model["id"] for model in models}
    except HTTPError as error:
        if error.code in (401, 403):
            raise ValueError(
                "OCS rejected the API key. Ask an OCS operator for the current student key."
            ) from None
        if error.code == 429:
            raise ValueError("OCS is busy. Wait a moment and try again.") from None
        raise ValueError(
            f"OCS model check failed (HTTP {error.code}). Try again or contact an OCS operator."
        ) from None
    except (URLError, TimeoutError, OSError):
        raise ValueError("Could not reach OCS. Check your connection and try again.") from None
    except (ValueError, KeyError, TypeError):
        raise ValueError("OCS returned an invalid model list. Contact an OCS operator.") from None
    if profile["model"]["id"] not in available:
        raise ValueError("OCS Bonsai is currently unavailable. Try again or contact an OCS operator.")


def launch_settings(
    client: str, executable: str, profile: dict, key: str
) -> tuple[list[str], dict[str, str]]:
    model = profile["model"]
    base_url = profile["baseUrl"]
    env = os.environ.copy()
    env.pop("OCS_API_KEY", None)
    if client == "copilot":
        env = {name: value for name, value in env.items() if not name.startswith("COPILOT_PROVIDER_")}
        env.update(
            COPILOT_OFFLINE="true",
            COPILOT_PROVIDER_TYPE="openai",
            COPILOT_PROVIDER_BASE_URL=base_url,
            COPILOT_PROVIDER_API_KEY=key,
            COPILOT_PROVIDER_WIRE_API="completions",
            COPILOT_PROVIDER_MAX_PROMPT_TOKENS=str(model["maxInputTokens"]),
            COPILOT_PROVIDER_MAX_OUTPUT_TOKENS=str(model["maxOutputTokens"]),
            COPILOT_MODEL=model["id"],
        )
        return [executable], env

    model_name = "openai/" + model["id"]
    env.update(
        OPENAI_API_KEY=key,
        OPENAI_API_BASE=base_url,
        OPENAI_BASE_URL=base_url,
        AIDER_OPENAI_API_KEY=key,
    )
    return [
        executable,
        "--openai-api-base", base_url,
        "--model", model_name,
        "--weak-model", model_name,
        "--editor-model", model_name,
        "--edit-format", "diff",
        "--no-gitignore",
        "--no-auto-commits",
        "--no-dirty-commits",
        "--no-add-gitignore-files",
        "--no-analytics",
        "--no-check-update",
        "--no-show-release-notes",
    ], env


def run_client(client: str, executable: str, profile: dict, key: str) -> int:
    command, env = launch_settings(client, executable, profile, key)
    if client == "copilot":
        return subprocess.run(command, env=env, check=False).returncode

    model = profile["model"]
    metadata = {
        "openai/" + model["id"]: {
            "max_tokens": model["maxOutputTokens"],
            "max_input_tokens": model["maxInputTokens"],
            "max_output_tokens": model["maxOutputTokens"],
            "input_cost_per_token": 0,
            "output_cost_per_token": 0,
            "litellm_provider": "openai",
            "mode": "chat",
        },
    }
    with TemporaryDirectory(prefix="ocs-aider-") as directory:
        config = Path(directory) / "model-metadata.json"
        config.write_text(json.dumps(metadata), encoding="utf-8")
        command.extend(["--model-metadata-file", str(config)])
        return subprocess.run(command, env=env, check=False).returncode


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", choices=INSTALL, help="Coding assistant to launch")
    client = parser.parse_args(argv).client
    executable = shutil.which(client)
    if executable is None:
        print(f"Install {client} first: {INSTALL[client]}", file=sys.stderr)
        return 1

    profile = json.loads(PROFILE.read_text(encoding="utf-8"))
    try:
        key = os.environ.get("OCS_API_KEY", "").strip()
        if not key and sys.stdin.isatty():
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)
                key = getpass.getpass("OCS student API key: ").strip()
        if not key:
            raise ValueError("Set OCS_API_KEY or start the launcher from an interactive terminal.")
        if any(not 33 <= ord(character) <= 126 for character in key):
            raise ValueError("Enter just the OCS student API key.")
        validate_key(profile, key)
        return run_client(client, executable, profile, key)
    except (ValueError, EOFError) as error:
        print(str(error) or "No OCS API key was entered.", file=sys.stderr)
        return 1
    except getpass.GetPassWarning:
        print("Could not hide input. Set OCS_API_KEY and try again.", file=sys.stderr)
        return 1
    except OSError:
        print(f"Could not start {client}. Check that it is installed and executable.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
