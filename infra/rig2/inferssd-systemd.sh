#!/bin/sh
# inferssd-systemd on Rig 2, as it runs now. Reconstructed from `docker inspect inferssd-systemd` on 2026-12-03.
# The container boots /lib/systemd/systemd (cgroup v2 bind-mounted); inferssd itself is started
# interactively via /root/start.sh inside the container (see infra/rig2/inferssd-start.sh).
# The launcher listens on the Docker bridge. This mapping limits the host API to loopback.
set -eu
docker run -d \
  --name inferssd-systemd \
  --restart unless-stopped \
  -p 127.0.0.1:8080:8080 \
  --gpus '"device=0"' \
  -v inferssd-data:/root/.local/share/inferssd \
  -v /sys/fs/cgroup:/sys/fs/cgroup:rw \
  inferssd-img
