"""Offline tests for the mastermac's (#0) desktop look (infra/macmini/ansible/tasks/desktop_look.yml).
No network: ocs-fleet is rendered from a made-up probe result."""

from __future__ import annotations

import configparser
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


def test_render_counts_only_nodes_in_use():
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
    missing = [s for s in sorted(srcs) if not (FILES / s).is_file()]
    assert not missing


def test_look_settings_enable_exactly_the_pinned_extensions():
    cp = configparser.ConfigParser(interpolation=None, comment_prefixes=("#",), strict=True)
    cp.optionxform = str
    cp.read_string((DESKTOP / "look.dconf").read_text())
    enabled = set(re.findall(r"'([^']+)'", cp["org/gnome/shell"]["enabled-extensions"]))
    pinned = {e["uuid"] for e in host_vars()["ocs_desktop_extensions"]}
    assert enabled == pinned
    assert "ocs-cockpit.desktop" in cp["org/gnome/shell"]["favorite-apps"]


def test_wallpaper_is_up_to_date_with_its_generator():
    spec = importlib.util.spec_from_file_location("wp", REPO / "scripts" / "visuals" / "mastermac_wallpaper.py")
    wp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wp)
    assert (DESKTOP / "ocs-cluster-wallpaper.svg").read_text() == wp.svg()


def test_no_serial_shown_on_screen():
    """fastfetch must not print the Mac's serial number (public repo, AGENTS.md)."""
    cfg = (DESKTOP / "fastfetch.jsonc").read_text().lower()
    assert '"serial' not in cfg and '"type": "board"' not in cfg and '"type": "bios"' not in cfg
