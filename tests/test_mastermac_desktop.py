"""Offline tests for the mastermac's (#0) desktop look (infra/macmini/ansible/tasks/desktop_look.yml).
No network: ocs-fleet is rendered from a made-up probe result."""

from __future__ import annotations

import configparser
import json
import importlib.machinery
import importlib.util
import re
from datetime import datetime
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
ANSIBLE = REPO / "infra" / "macmini" / "ansible"
FILES = ANSIBLE / "files"
DESKTOP = FILES / "desktop"

loader = importlib.machinery.SourceFileLoader("ocs_fleet", str(DESKTOP / "ocs-fleet"))
spec = importlib.util.spec_from_loader("ocs_fleet", loader)
fleet = importlib.util.module_from_spec(spec)
loader.exec_module(fleet)


def host_vars() -> dict:
    return yaml.safe_load((ANSIBLE / "host_vars" / "ocs-intelligence-macmini-0.yml").read_text())


def test_parse_range():
    assert fleet.parse_range("0-3,7, 9-10") == [0, 1, 2, 3, 7, 9, 10]
    assert fleet.parse_range("5") == [5]


def test_render_counts_only_nodes_in_use(monkeypatch):
    monkeypatch.setattr(fleet, "OUT", {29, 30})  # nodes set out of use with OCS_FLEET_OUT
    nodes = fleet.NODES
    state = {
        "wired": {n: (0.5 if n in (0, 25) else None) for n in nodes},
        "wifi": {n: (4.0 if n not in (3, 29, 30) else None) for n in nodes},
        "ray": {f"{fleet.PREFIX}.10"},
        "at": datetime(2026, 12, 7, 10, 0, 0),
    }
    text = fleet.ANSI.sub("", fleet.render(state, 120, 60))
    in_use = len([n for n in nodes if n not in fleet.OUT])
    # #3 is down on both links; #29/#30 are out of use and not counted
    assert f"{in_use - 1}/{in_use} up" in text
    assert "wired 2" in text
    assert "ray 1 nodes" in text
    assert "#29  out of use" in text
    for n in nodes:
        assert f"#{n:02d}" in text


def test_render_without_ray_or_probe():
    assert "probing" in fleet.ANSI.sub("", fleet.render(None, 80))
    state = {"wired": {n: None for n in fleet.NODES}, "wifi": {n: None for n in fleet.NODES},
             "ray": None, "at": datetime(2026, 12, 7)}
    assert "ray head not running" in fleet.ANSI.sub("", fleet.render(state, 80, 10))


def test_every_file_the_task_copies_exists():
    tasks = yaml.safe_load((ANSIBLE / "tasks" / "desktop_look.yml").read_text())
    srcs: set[str] = set()
    for t in tasks:
        copy = t.get("ansible.builtin.copy") or {}
        src = copy.get("src", "")
        if "{{" not in src and src:
            srcs.add(src)
        for item in t.get("loop", []) if isinstance(t.get("loop"), list) else []:
            if isinstance(item, dict) and "src" in item:
                srcs.add(f"desktop/{item['src']}")
            elif isinstance(item, str) and "desktop/{{ item }}" in str(copy.get("src", "")):
                srcs.add(f"desktop/{item}")
    assert srcs, "found no copied files"
    missing = [s for s in sorted(srcs) if not ((FILES / s).is_file() or (s.endswith("/") and (FILES / s).is_dir()))]
    assert not missing


def test_look_settings_enable_exactly_the_pinned_extensions():
    cp = configparser.ConfigParser(interpolation=None, comment_prefixes=("#",), strict=True)
    cp.optionxform = str
    cp.read_string((DESKTOP / "look.dconf").read_text())
    enabled = set(re.findall(r"'([^']+)'", cp["org/gnome/shell"]["enabled-extensions"]))
    pinned = {e["uuid"] for e in host_vars()["ocs_desktop_extensions"]}
    ours = {p.name for p in DESKTOP.glob("*@opencodingsociety.com")}   # kept as source in the repo
    assert ours == {"ocs-field@opencodingsociety.com"}
    assert enabled == pinned | ours
    assert "ocs-cockpit.desktop" in cp["org/gnome/shell"]["favorite-apps"]


wp_loader = importlib.machinery.SourceFileLoader("ocs_wallpaper", str(DESKTOP / "ocs-wallpaper"))
wp_spec = importlib.util.spec_from_loader("ocs_wallpaper", wp_loader)
wallpaper = importlib.util.module_from_spec(wp_spec)
wp_loader.exec_module(wallpaper)


def test_static_wallpaper_is_up_to_date():
    assert (DESKTOP / "ocs-cluster-wallpaper.svg").read_text() == wallpaper.svg(wallpaper.static_state())


def live_state() -> dict:
    nodes = {str(n): {"wired": None, "wifi": 3.0, "ray": n in (1, 2), "out": n in (29, 30)} for n in range(31)}
    nodes["7"]["wifi"] = None
    nodes["25"]["wired"] = 0.4
    return {"at": "2026-12-07T10:55:00", "ray_running": True, "nodes": nodes}


def test_live_wallpaper_shows_state():
    out = wallpaper.svg(live_state())
    assert "27/28 up" in out and "ray 2" in out and "since 10:55" in out
    assert out.count(f'stroke="{wallpaper.RED}" stroke-width="2"') == 1      # #7 down
    assert out.count('fill="url(#raydot)"') == 2                              # #1, #2 in Ray
    assert out.count(f'r="2" fill="{wallpaper.BASE}"') == 1                   # #25 wired


def test_notify_only_on_change(monkeypatch):
    sent = []
    monkeypatch.setattr(wallpaper.subprocess, "run", lambda cmd, **kw: sent.append(cmd))
    cur = live_state()
    wallpaper.notify({}, cur)                      # first run: nothing
    assert not sent
    prev = live_state()
    prev["nodes"]["7"]["wifi"] = 3.0               # #7 was up, now down
    cur["nodes"]["9"]["wifi"] = None
    prev["nodes"]["9"]["wifi"] = None
    cur["nodes"]["9"]["wired"] = 0.5               # #9 came back on its cable
    wallpaper.notify(prev, cur)
    assert [c[-2:] for c in sent] == [["Mac mini down", "#7"], ["Mac mini back", "#9"]]


def test_no_serial_shown_on_screen():
    """fastfetch must not print the Mac's serial number (public repo, AGENTS.md)."""
    cfg = (DESKTOP / "fastfetch.jsonc").read_text().lower()
    assert '"serial' not in cfg and '"type": "board"' not in cfg and '"type": "bios"' not in cfg


def test_one_missed_probe_is_not_down():
    prev = live_state()                           # #7 already down here
    cur = live_state()
    cur["nodes"]["12"]["wifi"] = None             # #12 misses once
    cur = wallpaper.smooth(prev, cur)
    assert cur["nodes"]["12"]["wifi"] == 3.0      # still shown up
    assert cur["nodes"]["7"]["wifi"] is None      # down stays down
    again = live_state()
    again["nodes"]["12"]["wifi"] = None           # #12 misses twice: now down
    again = wallpaper.smooth(cur, again)
    assert again["nodes"]["12"]["wifi"] is None and again["misses"]["12"] == 2


def test_ray_token_lookup(tmp_path, monkeypatch):
    monkeypatch.delenv("RAY_AUTH_TOKEN", raising=False)
    tok = tmp_path / "auth_token"
    tok.write_text("abc123\n")
    monkeypatch.setenv("RAY_AUTH_TOKEN_PATH", str(tok))
    assert fleet.ray_token() == "abc123"
    monkeypatch.setenv("RAY_AUTH_TOKEN", "fromenv")
    assert fleet.ray_token() == "fromenv"
    monkeypatch.delenv("RAY_AUTH_TOKEN")
    monkeypatch.setenv("RAY_AUTH_TOKEN_PATH", str(tmp_path / "missing"))
    assert fleet.ray_token() is None


MON = FILES / "monitoring"


def test_fleet_dashboard_is_valid_and_uses_the_provisioned_datasource():
    d = json.loads((MON / "ocs-fleet.json").read_text())
    assert d["uid"] == "ocs-fleet"
    ids = [p["id"] for p in d["panels"]]
    assert len(ids) == len(set(ids))
    for p in d["panels"]:
        assert p["datasource"]["uid"] == "prometheus"
        expr = p["targets"][0]["expr"]
        # the SMC's stuck 98 C sensor must not count as a temperature
        if "hwmon_temp" in expr:
            assert "coretemp" in expr


def test_vendored_dashboard_keeps_its_attribution():
    d = json.loads((MON / "node-exporter-full.json").read_text())
    assert "Apache License 2.0" in d["description"] and "rfmoz/grafana-dashboards" in d["description"]


def test_prometheus_targets_follow_the_reservations():
    import jinja2
    tpl = jinja2.Template((ANSIBLE / "templates" / "prometheus-macminis.yml.j2").read_text())
    for link, base in (("wifi", 50), ("wired", 10)):
        out = yaml.safe_load(tpl.render(ocs_metrics_link=link, ocs_metrics_nodes=[0, 7], ocs_lan_prefix="192.168.8"))
        assert out[1]["targets"] == [f"192.168.8.{base + 7}:9100"]
        assert out[1]["labels"] == {"instance": "ocs-intelligence-macmini-7", "node": "07"}


def test_head_secrets_stay_out_of_the_repo():
    hv = (ANSIBLE / "host_vars" / "ocs-intelligence-macmini-0.yml").read_text()
    assert "lookup('ansible.builtin.ini', 'MASTERMAC_GRAFANA_ADMIN_PASSWORD'" in hv
    cn = (ANSIBLE / "tasks" / "control_node.yml").read_text()
    assert "no_log: true" in cn and "NETBIRD_API_TOKEN" not in cn


DASH = FILES / "dashboard"
dash_loader = importlib.machinery.SourceFileLoader("ocs_dashboard", str(DASH / "ocs-dashboard"))
dash_spec = importlib.util.spec_from_loader("ocs_dashboard", dash_loader)
dashboard = importlib.util.module_from_spec(dash_spec)
dash_loader.exec_module(dashboard)


def test_dashboard_maps_ray_ips_to_post_it_numbers():
    assert dashboard.node_of_ip("192.168.8.10", "192.168.8") == 0     # head, wired
    assert dashboard.node_of_ip("192.168.8.37", "192.168.8") == 27    # wired .10+N
    assert dashboard.node_of_ip("192.168.8.77", "192.168.8") == 27    # Wi-Fi .50+N
    assert dashboard.node_of_ip("192.168.8.120", "192.168.8") is None
    assert dashboard.node_of_ip("10.0.0.12", "192.168.8") is None


def test_dashboard_page_and_config():
    page = (DASH / "index.html").read_text()
    assert "<!--INITIAL-->" in page and "/api/state" in page
    import jinja2
    hv = host_vars()
    racks = [[1, 2, 3, 4, 5, 6], [7, 8, 9, 10, 11, 12]]
    env = jinja2.Environment()
    env.filters["to_json"] = json.dumps          # Ansible's filter
    cfg = json.loads(env.from_string((ANSIBLE / "templates" / "ocs-dashboard.json.j2").read_text())
                     .render(ocs_lan_prefix="192.168.8", ocs_dashboard_racks=racks, ocs_dashboard_throttle_c=95))
    assert cfg["racks"] == racks and cfg["head"] == 0
    flat = [n for rack in hv["ocs_dashboard_racks"] for n in rack]
    assert sorted(flat) == list(range(1, 31)) and len(set(flat)) == 30


def test_every_file_the_dashboard_task_copies_exists():
    tasks = yaml.safe_load((ANSIBLE / "tasks" / "dashboard.yml").read_text())
    for t in tasks:
        copy = t.get("ansible.builtin.copy") or {}
        src = copy.get("src", "")
        if not src:
            continue
        if "{{ item.src }}" in src:
            for item in t["loop"]:
                assert (FILES / "dashboard" / item["src"]).is_file()
        else:
            assert (FILES / src).is_file(), src
