---
date: 2026-12-04
---

# Rig 1: Open WebUI port 3000 locked to EC2

This is the precondition for [decision 0017](../../docs/decisions/0017-open-webui-sign-in-with-ocs-accounts.md). Open WebUI will trust sign-in headers set by EC2 Nginx, so nothing else may reach it. Changed over NetBird SSH (`root@100.75.123.203`). Before the change, the operator laptop (on the `OCS_Intel` LAN and in the NetBird `outbound-only` group) checked the reachability.

## State found

- `open-webui` (`ghcr.io/open-webui/open-webui:main`, Open WebUI `0.11.3`) published `0.0.0.0:3000->8080/tcp` and `[::]:3000->8080/tcp`. Both addresses were served by `docker-proxy`.
- Docker `29.8.0`, `iptables v1.8.10 (nf_tables)`, no `/etc/docker/daemon.json`, `ufw` inactive. `DOCKER-USER` was empty. `FORWARD` policy `DROP`, with `-A FORWARD -j DOCKER-USER` first.
- The rig has a global IPv6 address on the LAN (`fdfb:…/64`).
- The Open WebUI image has `WEBUI_AUTH_TRUSTED_ROLE_HEADER` (3 matches in `routers/auths.py`).

## Change

Installed [`infra/rig/open-webui-firewall.sh`](../../infra/rig/open-webui-firewall.sh) as `/usr/local/sbin/ocs-open-webui-firewall.sh`, and [`ocs-open-webui-firewall.service`](../../infra/rig/ocs-open-webui-firewall.service) as `/etc/systemd/system/`. Then ran `systemctl enable --now`, and the unit reports `active`. Rules after:

```
-A DOCKER-USER ! -s 100.75.172.167/32 -p tcp -m conntrack --ctstate NEW --ctorigdstport 3000 -m comment --comment ocs-open-webui-3000 -j DROP
-A INPUT -p tcp -m tcp --dport 3000 -m comment --comment ocs-open-webui-3000 -j DROP   (ip6tables)
```

## Reachability (`GET /health`)

| From | Before | After |
|---|---|---|
| Laptop → `100.75.123.203:3000` (NetBird) | 200 | no answer (timeout) |
| Laptop → `192.168.8.112:3000` (LAN) | 200 | no answer (timeout) |
| Rig → its own IPv6 LAN address `:3000` | not tested | no answer |
| Rig → `127.0.0.1:3000` and `192.168.8.112:3000` (local, not forwarded) | 200 | 200 |
| `https://ai.opencodingsociety.com/health` and `/` (through EC2 Nginx) | 200 | 200 |

## Not tested

- A reboot, or a `systemctl restart docker`. The unit is `PartOf=docker.service` and `WantedBy=docker.service`, so it should run again after either one. A Docker restart was skipped because it restarts every container.
- Access from Rig 2 or a Mac mini. These use the same LAN and NetBird paths as the laptop.
