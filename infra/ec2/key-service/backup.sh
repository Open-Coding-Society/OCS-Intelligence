#!/bin/bash
set -euo pipefail
umask 077

cd -- "$(dirname -- "$0")"
backup_root="${STATE_DIRECTORY:?Start ocs-key-service-backup.service}"
backup="$(mktemp -d "$backup_root/.pending.XXXXXXXX")"
trap 'rm -rf -- "$backup"' EXIT

install -m 0600 .env "$backup/"
docker compose exec -T postgres pg_dump -U postgres -d ocs_litellm \
    --format=custom --no-owner </dev/null > "$backup/database.dump"
docker compose exec -T postgres pg_restore --list < "$backup/database.dump" > /dev/null

mv -T "$backup" "$backup_root/$(date -u +%Y%m%dT%H%M%SZ)"
find "$backup_root" -mindepth 1 -maxdepth 1 -type d \
    -name '20??????T??????Z' -mtime +6 -exec rm -rf -- {} +
