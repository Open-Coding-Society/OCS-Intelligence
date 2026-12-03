"""Check bootstrap and permanent legacy mappings without Docker."""

import re
import runpy
from pathlib import Path

import pytest


configure = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "infra/ec2/key-service/configure.py")
)
initialize = configure["initialize"]
add_legacy_key = configure["add_legacy_key"]
legacy_entry = configure["legacy_entry"]


def test_configure_preserves_existing_keys_and_writes_private_files(tmp_path):
    initialize(tmp_path)
    env = tmp_path / ".env"
    original = env.read_text()
    bridge = dict(line.split("=", 1) for line in original.splitlines())[
        "GATEWAY_INBOUND_API_KEY"
    ]
    assert add_legacy_key(tmp_path, "old-secret", "sk-first-key")
    assert not add_legacy_key(tmp_path, "old-secret", "sk-first-key")
    assert add_legacy_key(tmp_path, "OLD-secret", "sk-second-key")
    with pytest.raises(ValueError, match="already has"):
        add_legacy_key(tmp_path, "old-secret", "sk-other-key")
    with pytest.raises(ValueError, match="separate backing"):
        add_legacy_key(tmp_path, "third-secret", "sk-first-key")

    initialize(tmp_path)
    assert env.read_text() == original
    assert bridge in (tmp_path / "nginx-bridge.conf").read_text()
    assert len((tmp_path / "nginx-legacy.map").read_text().splitlines()) == 2
    for path in tmp_path.iterdir():
        assert path.stat().st_mode & 0o777 == 0o600


def test_legacy_regex_quotes_punctuation_and_keeps_token_case():
    old_key = 'aBg-"${x}\\?'
    pattern, _ = legacy_entry(old_key, "sk-backing")
    # Unquote the Nginx string once and use Python's pre-3.14 spelling of PCRE \z.
    regex = pattern[2:-1].replace(r"\\", "\\").replace(r"\z", r"\Z")
    assert re.match(regex, f"bEaReR {old_key}")
    assert not re.match(regex, f"Bearer {old_key.lower()}")
    assert not re.match(regex, f"Bearer {old_key}\n")
    assert not re.match(regex, f"Bearer {old_key}other")
