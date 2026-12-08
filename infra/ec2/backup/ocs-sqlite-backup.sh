#!/bin/sh
# Nightly consistent copies of the SQLite databases on EC2 (Open WebUI, student keys), kept 7 days.
# SQLite's online backup API copies a live database safely, so nothing has to stop. The daily EBS
# snapshot of the root disk (infra/aws/dlm-ec2-root-daily.json, an hour later) then carries these
# copies off the machine together with LiteLLM's PostgreSQL. Runbook: docs/operations/open-webui.md#back-up
set -eu
DEST=/var/backups/ocs
STAMP=$(date -u +%Y%m%d)
umask 077
mkdir -p "$DEST"

python3 - "$DEST" "$STAMP" <<'PY'
import gzip, os, shutil, sqlite3, sys
dest, stamp = sys.argv[1], sys.argv[2]
for name, path in (
    ("open-webui", "/var/lib/ocs-open-webui/webui.db"),
    ("open-webui-vectors", "/var/lib/ocs-open-webui/vector_db/chroma.sqlite3"),
    ("student-keys", "/var/lib/ocs-webui-auth/keys.db"),
):
    if not os.path.exists(path):
        print(f"skip {name}: {path} missing"); continue
    tmp = os.path.join(dest, f".{name}-{stamp}.db")
    src = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    out = sqlite3.connect(tmp)
    src.backup(out); out.close(); src.close()
    with open(tmp, "rb") as f, gzip.open(os.path.join(dest, f"{name}-{stamp}.db.gz"), "wb") as g:
        shutil.copyfileobj(f, g)
    os.remove(tmp)
    print(f"ok {name}")
PY

# Open WebUI's uploaded files, if any.
if [ -d /var/lib/ocs-open-webui/uploads ]; then
    tar czf "$DEST/open-webui-uploads-$STAMP.tgz" -C /var/lib/ocs-open-webui uploads
fi

find "$DEST" -maxdepth 1 -type f -mtime +7 -delete
ls -la "$DEST"
