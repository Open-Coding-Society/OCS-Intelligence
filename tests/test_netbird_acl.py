"""Offline tests for infra/netbird: acl.json invariants and apply.py's diff/payload logic. No network."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent / "infra" / "netbird"
spec = importlib.util.spec_from_file_location("netbird_apply", HERE / "apply.py")
nb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nb)

ACL = json.loads((HERE / "acl.json").read_text())


def live_from_acl(acl: dict) -> tuple[list[dict], list[dict]]:
    """Fake API responses that exactly match acl.json."""
    groups = [{"id": f"g-{n}", "name": n, "peers": [{"name": p} for p in s["peers"] or []]} for n, s in acl["groups"].items()]
    policies = [{"name": p["name"], "enabled": True, "rules": [{
        "sources": [{"name": g} for g in p["sources"]],
        "destinations": [{"name": g} for g in p["destinations"]],
        "protocol": p["protocol"], "ports": p["ports"], "bidirectional": p["bidirectional"],
    }]} for p in acl["policies"]]
    policies.append({"name": "Default", "enabled": acl["default_policy_enabled"], "rules": []})
    return groups, policies


def test_nothing_can_reach_outbound_only_peers():
    for p in ACL["policies"]:
        assert "outbound-only" not in p["destinations"], p["name"]
        if "outbound-only" in p["sources"]:
            assert p["bidirectional"] is False, p["name"]
    assert ACL["default_policy_enabled"] is False


def test_gateway_can_reach_orchestrator():
    rule = next(p for p in ACL["policies"] if p["name"] == "gateway-to-rigs")
    assert "9000" in rule["ports"] and rule["destinations"] == ["ocs-rigs"]


def test_policies_reference_defined_groups():
    for p in ACL["policies"]:
        assert set(p["sources"]) | set(p["destinations"]) <= set(ACL["groups"]), p["name"]


def test_diff_is_empty_when_live_matches():
    assert nb.diff(ACL, *live_from_acl(ACL)) == []


def test_diff_reports_missing_policy_member_change_and_default():
    groups, policies = live_from_acl(ACL)
    policies = [p for p in policies if p["name"] != "gateway-to-rigs"]
    next(p for p in policies if p["name"] == "Default")["enabled"] = True
    next(g for g in groups if g["name"] == "outbound-only")["peers"].append({"name": "new-laptop"})
    problems = nb.diff(ACL, groups, policies)
    assert "policy gateway-to-rigs: missing" in problems
    assert any(s.startswith("group outbound-only: members") for s in problems)
    assert any(s.startswith("policy Default: enabled=True") for s in problems)


def test_diff_reports_changed_rule():
    groups, policies = live_from_acl(ACL)
    next(p for p in policies if p["name"] == "outbound-only-to-infra")["rules"][0]["bidirectional"] = True
    assert any(s.startswith("policy outbound-only-to-infra: rules differ") for s in nb.diff(ACL, groups, policies))


def test_policy_payload_uses_group_ids_and_omits_ports_for_all():
    ids = {n: f"id-{n}" for n in ACL["groups"]}
    allp = nb.policy_payload(next(p for p in ACL["policies"] if p["name"] == "outbound-only-to-infra"), ids)
    rule = allp["rules"][0]
    assert rule["sources"] == ["id-outbound-only"] and "ports" not in rule and rule["bidirectional"] is False
    tcp = nb.policy_payload(next(p for p in ACL["policies"] if p["name"] == "gateway-to-rigs"), ids)
    assert tcp["rules"][0]["ports"] == ["9000"]


def test_macminis_reachable_only_one_way_and_membership_not_compared():
    rule = next(p for p in ACL["policies"] if p["name"] == "operators-to-macminis")
    assert rule["destinations"] == ["ocs-macminis"] and rule["bidirectional"] is False
    assert ACL["groups"]["ocs-macminis"]["peers"] is None
    groups, policies = live_from_acl(ACL)
    next(g for g in groups if g["name"] == "ocs-macminis")["peers"] = [{"name": "ocs-intelligence-c07test"}]
    assert nb.diff(ACL, groups, policies) == []


def test_nothing_can_reach_teammates_and_they_stay_off_ec2_and_rigs():
    for p in ACL["policies"]:
        assert "ocs-team" not in p["destinations"], p["name"]
        if "ocs-team" in p["sources"]:
            assert p["bidirectional"] is False, p["name"]
            assert not {"ocs-gateway", "ocs-rigs"} & set(p["destinations"]), p["name"]


def test_gateway_reaches_only_the_head_on_dashboard_and_llm_ports():
    rule = next(p for p in ACL["policies"] if p["name"] == "gateway-to-head")
    assert rule["destinations"] == ["ocs-head"] and sorted(rule["ports"]) == ["8099", "9000"]
    assert ACL["groups"]["ocs-head"]["peers"] == ["ocs-intelligence-macmini-0"]
    for p in ACL["policies"]:
        if "ocs-gateway" in p["sources"]:
            assert "ocs-macminis" not in p["destinations"], p["name"]


def test_lan_network_is_routed_by_the_head_and_only_people_reach_it():
    net = next(n for n in ACL["networks"] if n["name"] == "ocs-lan")
    assert "192.168.8.0/24" in [r["address"] for r in net["resources"]]
    assert [r["peer"] for r in net["routers"]] == ACL["groups"]["ocs-head"]["peers"]
    sources = {s for p in ACL["policies"] if "ocs-lan" in p["destinations"] for s in p["sources"]}
    assert sources == {"outbound-only"}


def test_teammates_lan_resources_leave_out_the_rigs_and_the_dhcp_pool():
    import ipaddress
    team_groups = {d for p in ACL["policies"] if "ocs-team" in p["sources"] for d in p["destinations"]}
    nets = [ipaddress.ip_network(r["address"]) for n in ACL["networks"] for r in n["resources"]
            if set(r["groups"]) & team_groups]
    assert nets, "teammates should reach part of the LAN"
    reach = lambda ip: any(ipaddress.ip_address(ip) in n for n in nets)
    assert reach("192.168.8.1") and reach("192.168.8.10") and reach("192.168.8.40") and reach("192.168.8.89")
    for ip in ["192.168.8.112", "192.168.8.213", "192.168.8.100", "192.168.8.249"]:
        assert not reach(ip), ip


def test_network_diff_matches_acl_and_spots_a_missing_network():
    live = {n["name"]: nb.network_spec_summary(n) for n in ACL["networks"]}
    assert nb.network_diff(ACL, live) == []
    assert nb.network_diff(ACL, {}) == ["network ocs-lan: missing"]
    resources = [{"name": r["name"], "address": r["address"], "enabled": True, "groups": [{"name": g} for g in r["groups"]]}
                 for r in ACL["networks"][0]["resources"]]
    routers = [{"peer": "pid", "masquerade": True, "metric": 9999, "enabled": True}]
    summary = nb.network_summary({}, resources, routers, {"pid": "ocs-intelligence-macmini-0"})
    assert summary == nb.network_spec_summary(ACL["networks"][0])
