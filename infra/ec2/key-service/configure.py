"""Generate the protected EC2 key-service environment file."""

import argparse
import fcntl
import os
import secrets
import tempfile
from pathlib import Path


def initialize(directory: Path) -> None:
    env_path = directory / ".env"
    if env_path.exists():
        return
    values = {
        "POSTGRES_PASSWORD": secrets.token_hex(32),
        "OCS_DB_PASSWORD": secrets.token_hex(32),
        "LITELLM_MASTER_KEY": f"sk-{secrets.token_hex(32)}",
        "LITELLM_SALT_KEY": secrets.token_hex(32),
        "GATEWAY_INBOUND_API_KEY": secrets.token_hex(32),
    }
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="ascii", dir=directory, delete=False
    ) as stream:
        temporary = Path(stream.name)
        try:
            stream.writelines(f"{name}={value}\n" for name, value in values.items())
            stream.flush()
            os.fsync(stream.fileno())
            temporary.replace(env_path)
        finally:
            temporary.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path("/etc/ocs-key-service"))
    parser.add_argument("command", choices=("init",))
    args = parser.parse_args()

    os.umask(0o077)
    try:
        args.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if args.directory.stat().st_mode & 0o077:
            parser.error("The key service configuration directory must be private (mode 0700)")
        with (args.directory / ".configure.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            initialize(args.directory)
        print("Protected key service configuration is ready.")
    except OSError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
