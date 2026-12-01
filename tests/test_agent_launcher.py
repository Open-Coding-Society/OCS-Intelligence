import json
from pathlib import Path
from urllib.error import HTTPError

import pytest

from scripts import agent


PROFILE = json.loads(agent.PROFILE.read_text())


@pytest.mark.parametrize("client", ["copilot", "aider"])
def test_harness_receives_student_key_only_in_child_environment(client, monkeypatch):
    monkeypatch.setenv("OCS_API_KEY", "student-test-key")
    monkeypatch.setenv("COPILOT_PROVIDER_BEARER_TOKEN", "old-token")
    monkeypatch.setenv("AIDER_OPENAI_API_KEY", "old-key")
    command, env = agent.launch_settings(client, "/example/executable", PROFILE, "student-test-key")

    assert "student-test-key" not in command
    assert "OCS_API_KEY" not in env
    assert command[0] == "/example/executable"
    if client == "copilot":
        assert "COPILOT_PROVIDER_BEARER_TOKEN" not in env
        assert env["COPILOT_PROVIDER_WIRE_API"] == "completions"
        assert env["COPILOT_PROVIDER_API_KEY"] == "student-test-key"
        assert env["COPILOT_PROVIDER_BASE_URL"] == PROFILE["baseUrl"]
        assert env["COPILOT_MODEL"] == PROFILE["model"]["id"]
        assert env["COPILOT_PROVIDER_MAX_PROMPT_TOKENS"] == "65536"
    else:
        assert env["AIDER_OPENAI_API_KEY"] == "student-test-key"
        assert env["OPENAI_API_BASE"] == PROFILE["baseUrl"]
        assert "openai/" + PROFILE["model"]["id"] in command
        assert "--no-auto-commits" in command


def test_invalid_key_does_not_start_harness(monkeypatch, capsys):
    class MockOpener:
        def open(self, request, timeout):
            assert request.full_url == PROFILE["baseUrl"] + "/models"
            assert request.headers["Authorization"] == "Bearer bad-key"
            raise HTTPError(request.full_url, 401, "bad-key", {}, None)

    monkeypatch.setenv("OCS_API_KEY", "bad-key")
    monkeypatch.setattr(agent, "build_opener", lambda handler: MockOpener())
    monkeypatch.setattr(agent.shutil, "which", lambda client: str(Path("/mock") / client))
    monkeypatch.setattr(agent.subprocess, "run", lambda *a, **k: pytest.fail("unexpected launch"))

    assert agent.main(["copilot"]) == 1
    error = capsys.readouterr().err
    assert "OCS rejected the API key" in error
    assert "bad-key" not in error
