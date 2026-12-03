"""Generate protected key-service configuration and add exact legacy mappings."""

import argparse
import fcntl
import os
import re
import secrets
import tempfile
import warnings
from getpass import GetPassWarning, getpass
from pathlib import Path


def write_private(path: Path, content: str) -> None:
    """Replace a secret file without leaving partial configuration on disk."""
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="ascii", dir=path.parent, delete=False
    ) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def initialize(directory: Path) -> None:
    env_path = directory / ".env"
    if not env_path.exists():
        values = {
            "POSTGRES_PASSWORD": secrets.token_hex(32),
            "OCS_DB_PASSWORD": secrets.token_hex(32),
            "LITELLM_MASTER_KEY": f"sk-{secrets.token_hex(32)}",
            "LITELLM_SALT_KEY": secrets.token_hex(32),
            "GATEWAY_INBOUND_API_KEY": secrets.token_hex(32),
        }
        write_private(
            env_path, "".join(f"{name}={value}\n" for name, value in values.items())
        )

    values = dict(
        line.split("=", 1)
        for line in env_path.read_text(encoding="ascii").splitlines()
        if line and not line.startswith("#")
    )
    bridge = values.get("GATEWAY_INBOUND_API_KEY", "")
    if not re.fullmatch(r"[A-Za-z0-9._~-]{32,}", bridge):
        raise ValueError("The generated bridge credential is missing or malformed")
    write_private(
        directory / "nginx-bridge.conf",
        f'proxy_set_header Authorization "Bearer {bridge}";\n',
    )
    mapping = directory / "nginx-legacy.map"
    if not mapping.exists():
        write_private(mapping, "")


def legacy_entry(legacy_key: str, virtual_key: str) -> tuple[str, str]:
    if (
        not legacy_key
        or legacy_key != legacy_key.strip()
        or not all(
            32 <= ord(character) <= 255 and ord(character) != 127
            for character in legacy_key
        )
    ):
        raise ValueError("Enter the exact non-empty legacy credential without surrounding whitespace")
    if not re.fullmatch(r"sk-[A-Za-z0-9_-]+", virtual_key):
        raise ValueError("Enter a generated LiteLLM virtual key")

    # Quote each byte for PCRE and protect the backslash from Nginx's config parser.
    encoded = "".join(f"\\\\x{ord(character):02x}" for character in legacy_key)
    return f'"~^(?i:Bearer) {encoded}\\\\z"', f'"Bearer {virtual_key}";'


def add_legacy_key(directory: Path, legacy_key: str, virtual_key: str) -> bool:
    pattern, destination = legacy_entry(legacy_key, virtual_key)
    path = directory / "nginx-legacy.map"
    content = path.read_text(encoding="ascii")
    entry = f"{pattern} {destination}"
    for line in content.splitlines():
        if line == entry:
            return False
        if line.startswith(f"{pattern} "):
            raise ValueError("This legacy key already has a backing key")
        if line.endswith(f" {destination}"):
            raise ValueError("Use a separate backing key for each distinct legacy key")
    write_private(path, content + entry + "\n")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path("/etc/ocs-key-service"))
    parser.add_argument("command", choices=("init", "add-legacy"))
    args = parser.parse_args()

    os.umask(0o077)
    args.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if args.directory.stat().st_mode & 0o077:
        parser.error("The key service configuration directory must be private (mode 0700)")
    try:
        with (args.directory / ".configure.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if args.command == "init":
                initialize(args.directory)
                print("Protected key service configuration is ready.")
            else:
                # getpass otherwise falls back to an input method that can echo secrets.
                with warnings.catch_warnings():
                    warnings.simplefilter("error", GetPassWarning)
                    changed = add_legacy_key(
                        args.directory,
                        getpass("Existing legacy key: "),
                        getpass("Dedicated LiteLLM backing key: "),
                    )
                print("Legacy mapping added." if changed else "Legacy mapping already exists.")
    except (OSError, ValueError, GetPassWarning, EOFError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
