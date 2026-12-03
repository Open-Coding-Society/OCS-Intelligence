"""Check that bootstrap generates private credentials and preserves them on rerun."""

import re
import runpy
from pathlib import Path


initialize = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "infra/ec2/key-service/configure.py")
)["initialize"]


def test_configure_generates_distinct_private_credentials(tmp_path):
    initialize(tmp_path)
    env = tmp_path / ".env"
    original = env.read_text()
    values = dict(line.split("=", 1) for line in original.splitlines())
    assert set(values) == {
        "POSTGRES_PASSWORD",
        "OCS_DB_PASSWORD",
        "LITELLM_MASTER_KEY",
        "LITELLM_SALT_KEY",
        "GATEWAY_INBOUND_API_KEY",
    }
    assert re.fullmatch(r"sk-[0-9a-f]{64}", values["LITELLM_MASTER_KEY"])
    assert len(set(values.values())) == len(values)
    assert env.stat().st_mode & 0o777 == 0o600

    initialize(tmp_path)
    assert env.read_text() == original
    assert list(tmp_path.iterdir()) == [env]
