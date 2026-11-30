#!/usr/bin/env python3
"""Block Mac mini serial numbers from entering the repo (it's public; serials stay in the
gitignored infra/macmini/macminis.csv).

  no_serials.py diff         # pre-commit: the lines this commit adds
  no_serials.py msg <file>   # commit-msg: the commit message

Flags anything shaped like an Apple serial of ours (C07R + 8 letters/digits) and any
serial in the local table, in any case. Placeholders below are allowed.
Turn on once per clone:  git config core.hooksPath scripts/githooks
Standard library only.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TABLE = ROOT / "infra" / "macmini" / "macminis.csv"
PLACEHOLDERS = {"C07RX0ABG1J1", "C07RXXXXXXXX"}   # the test's fake serial; the history-scrub marker
SHAPE = re.compile(r"C07R[A-Z0-9]{8}", re.I)


def known_serials() -> set[str]:
    if not TABLE.exists():
        return set()
    return {m.group(1).upper() for m in re.finditer(r"(?m)^\d+,(\w+)", TABLE.read_text())}


def hits(text: str) -> list[str]:
    found = {m.upper() for m in SHAPE.findall(text)}
    upper = text.upper()
    found |= {s for s in known_serials() if s in upper}
    return sorted(found - PLACEHOLDERS)


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "diff"
    if mode == "msg":
        text, where = Path(sys.argv[2]).read_text(), "the commit message"
    else:
        diff = subprocess.run(["git", "diff", "--cached", "-U0", "--no-color", "--", ".",
                               ":(exclude)infra/macmini/macminis.csv"],
                              capture_output=True, text=True, check=True).stdout
        text = "\n".join(l[1:] for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++"))
        where = "the staged changes"
    found = hits(text)
    if found:
        # Show only the last 4 characters, so the warning itself doesn't spread them.
        shown = ", ".join("…" + s[-4:] for s in found)
        print(f"BLOCKED: {len(found)} Mac mini serial number(s) in {where} ({shown}).\n"
              "Serials stay in the gitignored infra/macmini/macminis.csv; write "
              "'its real serial is in the local table' instead.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
