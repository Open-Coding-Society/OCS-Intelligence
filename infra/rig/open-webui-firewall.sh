#!/bin/sh
# RETIRED 2026-12-08: removed from Rig 1 with the old Open WebUI (Open WebUI runs on EC2 now, decision 0018).
# Kept so dated evidence keeps resolving; not deployed anywhere.
# Only EC2 Nginx may open connections to Open WebUI on Rig 1 (decision 0017).
#
# Open WebUI trusts the X-OCS-* sign-in headers that EC2 Nginx sets, so anyone else who reaches it
# could claim to be any user. Docker publishes port 3000 on every interface (`-p 3000:8080`), and
# NetBird's outbound-only-to-infra and rigs-to-rigs policies allow it too. These rules sit in
# DOCKER-USER, which Docker runs before its own rules for published ports, so they cover the LAN
# address and NetBird alike. IPv6 to port 3000 is refused outright: EC2 comes over NetBird IPv4.
#
# Run by ocs-open-webui-firewall.service after docker.service. Safe to run again: old copies of
# the rules are removed first.
set -eu

EC2_NETBIRD_IP=100.75.172.167
PORT=3000
TAG="ocs-open-webui-3000"

remove_tagged() {  # $1 = iptables or ip6tables, $2 = chain
    "$1" -S "$2" 2>/dev/null | grep -- "--comment $TAG" | sed 's/^-A /-D /' | while read -r rule; do
        # shellcheck disable=SC2086
        "$1" $rule
    done
}

remove_tagged iptables DOCKER-USER
remove_tagged ip6tables INPUT

# ctorigdstport matches the published port before Docker's DNAT changes it to 8080.
iptables -I DOCKER-USER -p tcp -m conntrack --ctstate NEW --ctorigdstport "$PORT" \
    ! -s "$EC2_NETBIRD_IP" -m comment --comment "$TAG" -j DROP

# Without Docker IPv6, [::]:3000 is served by docker-proxy on the host, which DOCKER-USER never sees.
ip6tables -I INPUT -p tcp --dport "$PORT" -m comment --comment "$TAG" -j DROP

echo "Open WebUI :$PORT now accepts new connections only from $EC2_NETBIRD_IP (IPv4); IPv6 refused."
