import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest


@pytest.fixture
def request_script(tmp_path, monkeypatch):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    root_script = Path(__file__).resolve().parents[1] / "scripts" / "request.sh"
    script = scripts / "request.sh"
    shutil.copyfile(root_script, script)
    (tmp_path / ".env").write_text(
        "OCS_BASE_URL=https://example.invalid/v1\nOCS_API_KEY=fixture-student-key\n",
        encoding="utf-8",
    )

    log = tmp_path / "curl.jsonl"
    curl = tmp_path / "curl"
    curl.write_text(
        '#!/usr/bin/env python3\n'
        'import json, os, sys\n'
        'from pathlib import Path\n'
        'with Path(os.environ["CURL_LOG"]).open("a") as output:\n'
        '    print(json.dumps(sys.argv[1:]), file=output)\n'
        'if any(value.endswith("/models") for value in sys.argv[1:]):\n'
        '    print(json.dumps({"data": [{"id": "rig2-test-model"}]}))\n'
        'else:\n'
        '    print("{}")\n',
        encoding="utf-8",
    )
    curl.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ['PATH']}")
    monkeypatch.setenv("CURL_LOG", str(log))
    monkeypatch.setenv("OCS_API_KEY", "fixture-exported-key")
    return script, log


def test_rig2_discovers_model_and_sends_no_bearer_token(request_script):
    script, log = request_script
    subprocess.run(
        [
            "bash", str(script), "--rig2", "--stream", "--reasoning-effort", "low",
            "--thinking-budget", "32", "Fix the loop.",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    discovery, completion = map(json.loads, log.read_text(encoding="utf-8").splitlines())
    assert "http://127.0.0.1:18080/v1/models" in discovery
    assert "http://127.0.0.1:18080/v1/chat/completions" in completion
    assert all("Authorization" not in argument for argument in discovery + completion)
    assert "-N" in completion
    body = json.loads(completion[completion.index("-d") + 1])
    assert body["model"] == "rig2-test-model"
    assert body["reasoning_effort"] == "low"
    assert body["thinking_budget_tokens"] == 32
    assert body["messages"] == [{"role": "user", "content": "Fix the loop."}]


def test_public_request_keeps_existing_default_model_and_auth(request_script):
    script, log = request_script
    subprocess.run(["bash", str(script), "Hello"], check=True, capture_output=True, text=True)
    (completion,) = map(json.loads, log.read_text(encoding="utf-8").splitlines())
    assert "https://example.invalid/v1/chat/completions" in completion
    assert "Authorization: Bearer fixture-student-key" in completion
    body = json.loads(completion[completion.index("-d") + 1])
    assert body["model"] == "bonsai2.5:27b"
    assert "reasoning_effort" not in body


def test_public_request_rejects_private_reasoning_flag(request_script):
    script, log = request_script
    result = subprocess.run(
        ["bash", str(script), "--reasoning-effort", "medium"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert not log.exists()


def test_thinking_budget_leaves_room_for_answer(request_script):
    script, log = request_script
    result = subprocess.run(
        [
            "bash", str(script), "--rig2", "--reasoning-effort", "low", "--max-tokens", "84",
            "--thinking-budget", "84",
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "leave room for the answer" in result.stderr
    assert not log.exists()
