#!/bin/sh
# Upgrades the mastermac (#0, Ubuntu 24.04 desktop) to 26.04 like the rest of the fleet,
# unattended. Install as a service so it survives SSH disconnects and its own reboots:
#
#   sudo install -m 0755 mastermac-release-upgrade.sh /usr/local/sbin/ocs-release-upgrade
#   sudo install -m 0644 mastermac-release-upgrade.service /etc/systemd/system/ocs-release-upgrade.service
#   sudo systemctl daemon-reload && sudo systemctl enable --now --no-block ocs-release-upgrade
#
# Each start: if it's on 26.04 already, it disables itself (DONE). Otherwise it waits
# for package activity, repairs/finishes 24.04 updates, reboots if 24.04 asks to, and
# then runs do-release-upgrade non-interactively (old config files kept) and reboots.
# At most 3 reboots. Log: /var/log/ocs-release-upgrade.log. Then rerun the playbook
# on #0 from the laptop (docs/operations/set-up-mac-minis.md).
set -u
LOG=/var/log/ocs-release-upgrade.log
STATE=/var/lib/ocs-release-upgrade
exec >>"$LOG" 2>&1
mkdir -p "$STATE"
say() { echo "== $(date '+%F %T') $*"; }
# Success leaves no trace but the log: the unit, this script and its state go.
# A STOPPED run keeps everything, for looking into.
cleanup() {
    systemctl disable ocs-release-upgrade.service
    rm -f /etc/systemd/system/ocs-release-upgrade.service /usr/local/sbin/ocs-release-upgrade
    rm -rf "$STATE"
    systemctl daemon-reload
    say "removed the service, its script and its state; this log is all that's left"
}
done_() {
    say "$*"
    case "$*" in DONE*) cleanup;; *) systemctl disable ocs-release-upgrade.service;; esac
    exit 0
}
reboot_() {
    n=$(( $(cat "$STATE/reboots" 2>/dev/null || echo 0) + 1 )); echo "$n" > "$STATE/reboots"
    [ "$n" -gt 3 ] && done_ "STOPPED: asked to reboot $n times; something is wrong, see above"
    say "rebooting ($n): $*"; sync; systemctl reboot; exit 0
}

. /etc/os-release
say "start on $PRETTY_NAME, kernel $(uname -r)"
case "$VERSION_ID" in 26.*) done_ "DONE: running $PRETTY_NAME";; esac

# Let any running install finish (e.g. a playbook run), then repair an interrupted one.
while fuser /var/lib/dpkg/lock-frontend /var/lib/dpkg/lock >/dev/null 2>&1; do sleep 15; done
export DEBIAN_FRONTEND=noninteractive
APT="apt-get -y -q -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold"
dpkg --configure -a
$APT -f install
apt-get update -q
$APT full-upgrade || done_ "STOPPED: 24.04 full-upgrade failed, see above"
[ -e /var/run/reboot-required ] && reboot_ "24.04 updates need a reboot before the release upgrade"

sed -i 's/^Prompt=.*/Prompt=lts/' /etc/update-manager/release-upgrades
say "do-release-upgrade to the next LTS"
do-release-upgrade -f DistUpgradeViewNonInteractive
rc=$?
. /etc/os-release
say "do-release-upgrade exit $rc; /etc/os-release now says $PRETTY_NAME"
case "$VERSION_ID" in
    26.*) reboot_ "into $PRETTY_NAME";;
    *) done_ "STOPPED: still on $PRETTY_NAME after do-release-upgrade (exit $rc), see above";;
esac
