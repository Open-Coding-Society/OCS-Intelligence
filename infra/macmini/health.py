#!/usr/bin/env python3
"""Health check for the Mac mini fleet: one line per machine, OK or what's wrong.

  python3 infra/macmini/health.py              # all 29 (#0-#28), about 10 s
  python3 infra/macmini/health.py 3 7 26       # just these
  python3 infra/macmini/health.py --fix-wifi   # also restart Wi-Fi where it's broken
  python3 infra/macmini/health.py --json       # machine-readable

Run from a laptop on OCS_Intel. Each Mac mini is reached over SSH at its DHCP
reservation (Wi-Fi .50+N, else wired .10+N), pinned to the host key inventory.py
recorded for its name, and runs one read-only probe. NetBird status comes from the
NetBird API (NETBIRD_API_TOKEN in .env), so it shows peers the LAN can't see too.
Exit code 1 if any machine has a problem. Standard library only.
Guide: docs/operations/set-up-mac-minis.md#health-check
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ENV = REPO / ".env"
KNOWN = Path(os.environ.get("OCS_KNOWN_HOSTS", Path.home() / ".ssh/known_hosts_ocs_macminis"))
PREFIX = "192.168.8."
WIRED_BASE, WIFI_BASE = 10, 50          # as in ansible/reservations.py
FLEET = range(0, 29)                     # #0 (the mastermac) and #1-#28
RAY = "2.60.0"
SERVICES = ["netbird", "mbpfan", "docker", "zramswap", "macmini-autoresume", "chrony", "ocs-wifi-watchdog.timer"]
WIFI_RESTARTS_PER_DAY = 3     # more than this many watchdog restarts in 24 h: flag it
LIMITS = {"disk_pct": 85, "temp_c": 85, "mem_avail_mb": 1024}

# Runs as ocs, no sudo. Prints key=value lines.
PROBE = r"""
echo "host=$(hostname)"
echo "uptime_s=$(cut -d. -f1 /proc/uptime)"
echo "load=$(cut -d' ' -f1 /proc/loadavg)"
echo "wifi_ip=$(ip -4 -br a show wlp2s0 2>/dev/null | awk '{print $3}' | cut -d/ -f1)"
echo "wired_ip=$(ip -4 -br a show enp3s0f0 2>/dev/null | awk '{print $3}' | cut -d/ -f1)"
iw dev wlp2s0 link 2>/dev/null | grep -q '^Connected' && echo wifi_assoc=yes || echo wifi_assoc=no
# The router drops replies when all 28 ping at once (alone, each gets 3/3; 2026-12-01),
# so start at a random moment in the next 3 s, and try up to three rounds 2 s apart.
sleep "$(awk 'BEGIN{srand(); printf "%.2f", rand()*3}')"
r=no; for t in 1 2 3; do ping -c 3 -i 0.3 -W 2 -I wlp2s0 192.168.8.1 >/dev/null 2>&1 && { r=yes; break; }; sleep 2; done
# Pings can still be dropped when many ask at once; a TCP connect to the router's DNS
# port isn't. It only counts if traffic to the router leaves by Wi-Fi, which since the switch
# (wired main, 2026-12-14) is only when the cable is out.
if [ "$r" = no ] && ip -4 route get 192.168.8.1 | grep -q 'dev wlp2s0' && nc -z -w 3 192.168.8.1 53 2>/dev/null; then r=yes; fi
echo "wifi_router=$r"
echo "route_dev=$(ip -4 route show default | awk '{for(i=1;i<=NF;i++){if($i=="dev")d=$(i+1);if($i=="metric")m=$(i+1)}; print (m==""?0:m), d}' | sort -n | head -n 1 | cut -d' ' -f2)"
echo "failed_units=$(systemctl --failed --no-legend --plain 2>/dev/null | awk '{print $1}' | tr '\n' ' ')"
for s in SERVICES; do echo "svc_$s=$(systemctl is-active $s 2>/dev/null)"; done
# Synced if the kernel flag or chrony says so (the flag lags chrony for a moment).
{ [ "$(timedatectl show -p NTPSynchronized --value 2>/dev/null)" = yes ] || chronyc tracking 2>/dev/null | grep -q 'Leap status *: Normal'; } && echo ntp=yes || echo ntp=no
echo "disk_pct=$(df --output=pcent / | tail -n 1 | tr -dc 0-9)"
echo "mem_avail_mb=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)"
echo "temp_c=$(sensors 2>/dev/null | awk '/^Package id 0:/{gsub(/[^0-9.]/,"",$4); print int($4)}')"
echo "ray=$(/opt/ocs/venv/bin/python -c 'import ray; print(ray.__version__)' 2>/dev/null)"
[ -e /var/run/reboot-required ] && echo reboot_required=yes || echo reboot_required=no
echo "bootstrap=$(systemctl is-active ocs-bootstrap 2>/dev/null)"
# Wi-Fi restarts by the watchdog in the last day (ocs reads the journal through group adm).
echo "wifi_restarts_24h=$(journalctl -t ocs-wifi-watchdog --since -24h --no-pager 2>/dev/null | grep -c 'restarting Wi-Fi')"
""".replace("SERVICES", " ".join(SERVICES))

FIX_WIFI = "sudo -S -p '' systemctl restart netplan-wpa-wlp2s0 && sleep 15 && ping -c 2 -W 2 -I wlp2s0 192.168.8.1 >/dev/null && echo fixed || echo still-broken"


def env(name: str) -> str:
    if not ENV.exists():
        return ""
    return next((l.split("=", 1)[1].strip() for l in ENV.read_text().splitlines() if l.startswith(name + "=")), "")


def ssh(n: int, ip: str, command: str, stdin: str | None = None, timeout: int = 40) -> str | None:
    """Run command on Mac mini n at ip, pinned to its recorded host key. None if unreachable."""
    try:
        r = subprocess.run(
            ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "-o", "StrictHostKeyChecking=yes",
             "-o", f"UserKnownHostsFile={KNOWN}", "-o", "GlobalKnownHostsFile=/dev/null",
             "-o", f"HostKeyAlias=ocs-intelligence-macmini-{n}", "-o", "LogLevel=ERROR",
             f"ocs@{ip}", command], input=stdin, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None
    return r.stdout if r.returncode == 0 else None


def parse(out: str) -> dict[str, str]:
    return dict(line.split("=", 1) for line in out.splitlines() if "=" in line)


def probe(n: int) -> dict:
    """Try the Wi-Fi reservation, then wired; each twice (Wi-Fi can be slow to answer)."""
    for ip in (f"{PREFIX}{WIFI_BASE + n}", f"{PREFIX}{WIRED_BASE + n}") * 2:
        out = ssh(n, ip, "sh -s", PROBE)
        if out:
            return {"reached": ip, **parse(out)}
    return {"reached": None}


def netbird_peers() -> dict[str, dict] | None:
    token = env("NETBIRD_API_TOKEN")
    if not token:
        return None
    try:
        req = urllib.request.Request("https://api.netbird.io/api/peers", headers={"Authorization": f"Token {token}"})
        return {p["name"]: p for p in json.load(urllib.request.urlopen(req, timeout=15))}
    except Exception:  # noqa: BLE001 -- report it, don't fail the LAN check
        return None


def problems(n: int, h: dict, nb: dict[str, dict] | None) -> list[str]:
    """What's wrong with Mac mini n, from its probe h and the NetBird peer list."""
    name = f"ocs-intelligence-macmini-{n}"
    wifi_want, wired_want = f"{PREFIX}{WIFI_BASE + n}", f"{PREFIX}{WIRED_BASE + n}"
    p = []
    if nb is not None:
        peer = nb.get(name)
        if not peer:
            p.append("no NetBird peer")
        elif not peer.get("connected"):
            p.append(f"NetBird offline since {peer.get('last_seen', '?')[:16]}")
    if not h.get("reached"):
        return ["unreachable on LAN (.%d / .%d)" % (WIFI_BASE + n, WIRED_BASE + n)] + p
    if h.get("host") != name:
        p.append(f"hostname is {h.get('host')}")
    if h.get("wifi_assoc") != "yes":
        p.append("Wi-Fi not connected")
    elif h.get("wifi_router") != "yes":
        p.append("Wi-Fi connected but router doesn't answer")
    if h.get("wifi_ip") and h["wifi_ip"] != wifi_want:
        p.append(f"Wi-Fi on {h['wifi_ip']}, not {wifi_want}")
    if not h.get("wifi_ip") and h.get("wifi_assoc") == "yes":
        p.append("Wi-Fi has no address")
    if h.get("wired_ip") and h["wired_ip"] != wired_want:
        p.append(f"wired on {h['wired_ip']}, not {wired_want}")
    # Wired is the main link on every Mac mini since the GS348 switch (decision 0016);
    # Wi-Fi carries the traffic only when the cable is out.
    want_dev = "enp3s0f0" if h.get("wired_ip") else "wlp2s0"
    if h.get("route_dev") and h["route_dev"] != want_dev:
        p.append(f"internet goes via {h['route_dev']}, not {want_dev}")
    if h.get("failed_units", "").strip():
        p.append("failed: " + h["failed_units"].strip())
    down = [s for s in SERVICES if h.get(f"svc_{s}") != "active"]
    if down:
        p.append("not running: " + " ".join(down))
    if h.get("ntp") != "yes":
        p.append("clock not synced")
    for key, limit in LIMITS.items():
        v = h.get(key, "")
        if not v.isdigit():
            continue
        if (key == "mem_avail_mb" and int(v) < limit) or (key != "mem_avail_mb" and int(v) >= limit):
            p.append(f"{key}={v}")
    if h.get("ray") != RAY:
        p.append(f"ray {h.get('ray') or 'missing'} (want {RAY})")
    if h.get("reboot_required") == "yes":
        p.append("reboot pending (updates)")
    if h.get("bootstrap") in ("activating", "active"):
        p.append("setup still running")
    restarts = h.get("wifi_restarts_24h", "")
    if restarts.isdigit() and int(restarts) > WIFI_RESTARTS_PER_DAY:
        p.append(f"Wi-Fi restarted {restarts}x in 24 h by the watchdog (flaky)")
    return p


def wifi_broken(probs: list[str]) -> bool:
    return any(x.startswith(("Wi-Fi not connected", "Wi-Fi connected but")) for x in probs)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("numbers", nargs="*", type=int, help="Post-it numbers (default 0-28)")
    ap.add_argument("--fix-wifi", action="store_true", help="restart Wi-Fi where it's broken (needs sudo password in .env)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    numbers = a.numbers or list(FLEET)

    with ThreadPoolExecutor(32) as pool:
        nb_future = pool.submit(netbird_peers)
        results = dict(zip(numbers, pool.map(probe, numbers)))
        nb = nb_future.result()
    report = {n: {"probe": results[n], "problems": problems(n, results[n], nb)} for n in numbers}

    if a.fix_wifi:
        pw = env("MACMINI_SUDO_PASSWORD")
        for n, r in report.items():
            if wifi_broken(r["problems"]) and r["probe"].get("reached"):
                out = ssh(n, r["probe"]["reached"], FIX_WIFI, stdin=pw + "\n", timeout=60) or "no answer"
                r["problems"].append(f"--fix-wifi: {out.strip()}")

    if a.json:
        print(json.dumps(report, indent=2))
    else:
        if nb is None:
            print("(NetBird not checked: no NETBIRD_API_TOKEN in .env, or the API didn't answer)")
        for n, r in report.items():
            h = r["probe"]
            via = "" if not h.get("reached") else f"via .{h['reached'].rsplit('.', 1)[1]}"
            facts = "" if not h.get("reached") else (
                f"{h.get('temp_c') or '?'}°C disk {h.get('disk_pct') or '?'}% load {h.get('load') or '?'} "
                f"up {int(h.get('uptime_s') or 0) // 86400}d wifi-fix {h.get('wifi_restarts_24h') or '0'}")
            status = "OK" if not r["problems"] else "PROBLEM: " + "; ".join(r["problems"])
            print(f"#{n:<3} {via:9} {facts:45} {status}")
        bad = [n for n, r in report.items() if r["problems"]]
        print(f"\n{len(numbers) - len(bad)} of {len(numbers)} OK" + (f"; check {', '.join(f'#{n}' for n in bad)}" if bad else ""))
    return 1 if any(r["problems"] for r in report.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
