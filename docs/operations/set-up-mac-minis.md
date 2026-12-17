---
status: draft
last_verified: 2026-11-12
---

# How to set up the Mac minis after flashing (FIX stick, then Ansible)

By the end, every Mac mini is named `ocs-intelligence-macmini-N`, is on the OCS LAN over the wired switch with Wi-Fi as backup, has joined NetBird, and runs the same baseline: build tools, Docker, uv, Python 3.12, and Ray 2.60.0. The same playbook sets them all up, so a change is made once, in [`infra/macmini/ansible/`](../../infra/macmini/ansible/), and rerun.

**Draft:** tested on one Mac mini, `ocs-intelligence-macmini-25` ("silver"), on 2026-11-12/13. The playbook ran to the end. A rerun changed nothing, Wi-Fi alone worked with the cable unplugged, and NetBird and Ray were checked on the machine. Reboot and power-cut recovery over Wi-Fi alone both worked (2026-11-13). The FIX stick's current version, which has no prompt, and naming from the serial table aren't tested on a new machine yet. See the [pending playbook](../../evidence/pending-playbook.md).

## Before you start

- The Mac minis are flashed ([flash the Mac minis](./flash-mac-minis.md)) and wired to the OCS LAN.
- Your laptop is on the OCS LAN (`OCS_Intel`) and holds the SSH key that went into the ISO.
- The repo-root `.env` has the Mac mini values (template: [`.env.example`](../../.env.example)): `MACMINI_SUDO_PASSWORD`, `MACMINI_WIFI_SSID`, `MACMINI_WIFI_PASSWORD`, `NETBIRD_MACMINI_SETUP_KEY`. The setup key comes from `python3 infra/netbird/apply.py setup-key ocs-macminis` (it never expires, has unlimited uses, and adds each peer to `ocs-macminis`; revoke it in the NetBird dashboard if it leaks).
- `uv sync --group ansible` once.

## Steps

### 1. The FIX stick sets each Mac mini up by itself (one command per machine)

The stick turns on the wired port, then hands over to a setup kit that runs this same playbook **on the Mac mini itself**, as a service (`ocs-bootstrap`). Your laptop isn't needed, and the machines run in parallel.

Tested: #26 and #27 set themselves up from the stick alone on 2026-11-17 (about 20 min each). See the [pending playbook](../../evidence/pending-playbook.md).

**Build the stick (once, on the laptop):**

1. The repo `.env` needs `MACMINI_WIFI_SSID`, `MACMINI_WIFI_PASSWORD` and `NETBIRD_MACMINI_STICK_KEY`. The last is a setup key limited to 33 uses and 14 days: `python3 -c 'import sys; sys.path.insert(0,"infra/netbird"); import apply; print(apply.setup_key("ocs-macminis", days=14, uses=33))'`.
2. `infra/macmini/macminis.csv` holds the Post-it table (`number,serial`). It's gitignored.
3. `python3 infra/macmini/make_stick.py`. It builds the stick's contents in the gitignored `infra/macmini/build/stick`.
4. Plug in a FAT32 USB stick and put the contents on it with [`copy_to_stick.ps1`](../../infra/macmini/copy_to_stick.ps1). Run it from WSL, in the repo, with `D` replaced by the stick's drive letter, and add `-DryRun` first to see what it would do:

   ```bash
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w infra/macmini/copy_to_stick.ps1)" \
       -Source "$(wslpath -w infra/macmini/build/stick)" -Letter D
   ```

   It writes only to a drive that Windows reports as removable, on USB, not a boot or system disk, and 10 GB or smaller. It labels the stick `FIX`, deletes the stick's own files, copies the kit, checks every file's SHA256, and ejects the stick. Do one stick per run. The stick now holds the Wi-Fi password and the NetBird key, so keep it with the Mac minis and wipe it when the batch is done.

**At each Mac mini** (Ethernet plugged in; a keyboard; a monitor for the first few), log in as `ocs`, then:

```bash
sudo mount -L FIX /mnt; sudo sh /mnt/f
```

It prints the network line, then `#7 (serial C07…): setup started. You can pull the stick.` Pull it and move to the next machine.

- `#?` means the serial isn't in `macminis.csv`. The machine is still set up, but keeps its serial name. Fix the table, then rename it with `--tags hostname` from the laptop.
- No address, or `carrier=0`: check the cable and the port's light.

**What happens next, on its own** (about 20–30 minutes, with one reboot):

- **Kit:** `bootstrap.sh` copies the kit to `/root/ocs-bootstrap/` (root-only) and installs the pinned `uv`. It reads the serial from the firmware and looks up the number.
- **Service:** it starts `ocs-bootstrap.service`, which runs `run.sh`. That runs `uv tool run --from ansible-core==2.21.6 ansible-playbook` against `this-macmini` with a local connection.
- **Reboot:** when the upgrade brings a new kernel, the playbook marks the reboot, reboots, and the service runs it again after boot. (Ansible can't reboot its own controller and carry on.)
- **Failure:** it retries a minute later, up to 5 tries.
- **Success:** it deletes `secrets.env`, disables itself, and prints `DONE` to the console.
- **Watching:** `journalctl -fu ocs-bootstrap` on the machine shows progress, and `/var/log/ocs-bootstrap.log` holds the full log.

**Keep the Ethernet cable in until the machine says to unplug it.** The Wi-Fi card (BCM4360) needs the `wl` driver, which a fresh install doesn't have. The playbook downloads and builds it over the cable, reboots, and brings Wi-Fi up right after. Once Wi-Fi reaches the router, the screen shows `OCS setup #N: Wi-Fi is up (…). You can UNPLUG THE ETHERNET CABLE now`, about 12 minutes in. The rest (Python, NetBird, the Ray check) goes over Wi-Fi. On the 8-port switch, pull that cable and start the next machine in its port: the switch only has to hold the machines still on their first ~12 minutes.

**Afterwards, from the laptop** (on `OCS_Intel`): `infra/macmini/ansible/inventory.py --table` lists them, and `reservations.py --apply` gives each its fixed addresses.

**Without the kit** (just the `f` file on the stick), the stick only turns on the wired port, and the playbook is run from the laptop (steps 2–3). Machines flashed before 2026-11-12 need the stick either way: the install ran with no cable, so the installer disabled the wired port.

### 2. Check Ansible finds them

There's no list of IPs to keep. [`inventory.py`](../../infra/macmini/ansible/inventory.py) runs at the start of every playbook run: it tries SSH on every address of `192.168.8.0/24` (set `OCS_LAN` for another range), logs in as `ocs` with your key, and keeps the machines that report `Macmini7,1`. Each one is named by its hostname, and Ansible uses its wired address when it has one, its Wi-Fi address otherwise. So addresses can change (they do, after a reboot or when Wi-Fi comes up) and the next run still finds them.

```bash
cd infra/macmini/ansible
./inventory.py --table     # about 5 s: one line per Mac mini, with its wired and Wi-Fi addresses
```

A machine named `ocs-intelligence-macmini-N` gets `macmini_number` from its name. One still named by its serial gets it from `infra/macmini/macminis.csv` (`number,serial`, one row per Post-it; template [`macminis.example.csv`](../../infra/macmini/macminis.example.csv)), and the playbook renames it. That file is gitignored: serials identify the school's hardware, and the repo is public. To name one the FIX stick missed, create `host_vars/<its current hostname>.yml` with `macmini_number: 7`. Run `--tags hostname`, then delete that file (the new name carries the number). If it has already joined NetBird, rename its peer in the NetBird dashboard too: NetBird keeps the name a machine joined with.

Host keys are remembered by machine name in `~/.ssh/known_hosts_ocs_macminis`, so a moved address doesn't break SSH. A Mac mini whose key doesn't match the one remembered for its name is left out, and `--table` says so. After reflashing one, delete its line from that file.

Both netplans use `dhcp-identifier: mac`, so the router sees the same client after a reboot and usually hands back the same address. It's still DHCP.

### 3. Run the playbook

```bash
cd infra/macmini/ansible
uv run --group ansible ansible-playbook site.yml --limit ocs-intelligence-macmini-7   # one, to start
uv run --group ansible ansible-playbook site.yml                                      # all it finds
```

It's safe to rerun. The first run on a machine takes a while (a full upgrade, a reboot into the new kernel, the Wi-Fi driver build, and the Python packages). The internet link is shared and slow (about 84 Mb/s, [network](../architecture/network.md#the-ocs-lan)), so run big batches with `--forks 5` or less.

| Part (tag) | What it does |
|---|---|
| `base` | Point apt at the cache when it answers, wait for unattended-upgrades, repair an interrupted install, upgrade, reboot if needed, the package list in [`group_vars/macminis.yml`](../../infra/macmini/ansible/group_vars/macminis.yml), `ocs` in the `docker` group, open-file limits, cluster sysctls, zram swap, `mbpfan` fan control, power-on after a power cut, never sleep |
| `hostname` | `ocs-intelligence-macmini-N` when `macmini_number` is set |
| `network` | Right after `hostname`, so the cable can come out early: loads the `wl` Wi-Fi driver (built in `base`), then one netplan: wired DHCP (route metric 100, the main link, through the GS348 switch) and Wi-Fi on `MACMINI_WIFI_SSID` (metric 200, the backup). Checks Wi-Fi reaches the router; from the stick, then says the cable can come out |
| `cache` | Only on the cache host (silver, `ocs_cache_server: true` in `host_vars`): `apt-cacher-ng` on `:3142`, plus the locked wheels and the pinned `uv` on `http://<host>:8090/`. The others use it when it answers, and the internet when it doesn't (apt through `Proxy-Auto-Detect`; https repos such as NetBird's always go direct). |
| `python` | uv from Astral's installer (pinned version, `/usr/local/bin`), Python 3.12 managed by uv, and `/opt/ocs/venv` synced to [`cluster-requirements.txt`](../../infra/macmini/ansible/files/cluster-requirements.txt) |
| `netbird` | NetBird from its apt repo, as a service, joined with the setup key |
| `ray_check` | Runs 10 Ray tasks and prints the versions: on a throwaway local Ray before the node is in the cluster, and on the cluster (pinned to this node) once `ray-head`/`ray-worker` runs |
| `ray` | Joins the [Ray cluster](#the-ray-cluster): copies the head's token to `~ocs/.ray/auth_token` (0600), sets `RAY_AUTH_MODE=token` in `/etc/environment`, and runs `ray-head` on #0 or `ray-worker` everywhere else |

### 4. Use it

```bash
ssh ocs@<ip>          # or the NetBird IP from anywhere, from a peer in outbound-only
ray --version         # /opt/ocs/venv/bin is on the PATH for login shells
uv pip install --python /opt/ocs/venv/bin/python <pkg>   # one-off; add it to cluster-requirements.in to keep it
```

To add a Python package for every node: edit `cluster-requirements.in`, re-lock with the command at its top, and rerun with `--tags python`.

## Check it worked

- The playbook ends with `failed=0`. `ray_check` prints `ray 2.60.0 python 3.12.… result 285`.
- On the Mac mini: `ip -4 route` shows the default route on the wired interface (`enp3s0f0`) with metric 100, and a second one on `wlp2s0` with metric 200. Without a cable, only the Wi-Fi one.
- `netbird status` shows `Management: Connected`, and the peer shows up in the `ocs-macminis` group.

## The mastermac (#0)

#0 is the one Mac mini with a desktop (GNOME), a monitor and a keyboard. It gets the same playbook with [`host_vars/ocs-intelligence-macmini-0.yml`](../../infra/macmini/ansible/host_vars/ocs-intelligence-macmini-0.yml):
- **Network:** `ocs_manage_network: false`, so NetworkManager keeps the network and the desktop's Wi-Fi menu keeps working. [`network_desktop.yml`](../../infra/macmini/ansible/tasks/network_desktop.yml) gives it a saved `OCS_Intel` connection, a root-only keyfile. NetworkManager prefers the cable when one is plugged in.
- **Screen:** [`desktop.yml`](../../infra/macmini/ansible/tasks/desktop.yml) stops GNOME blanking the screen when idle (locked dconf defaults, for the desktop and the login screen).
- **Desktop look and cluster-head tools:** [`desktop_look.yml`](../../infra/macmini/ansible/tasks/desktop_look.yml) (also tag `desktop`) installs Ghostty, starship, fastfetch and four pinned shell extensions, loads the look into `ocs`'s dconf, and adds the live cluster wallpaper (`ocs-wallpaper`, a user timer) and the cockpit (`ocs-fleet` + `btop` in tmux). How to use and change it: [the mastermac's desktop](../guides/mastermac-desktop.md).
- **Control node** (team decision 2026-12-08): [`control_node.yml`](../../infra/macmini/ansible/tasks/control_node.yml) (tag `control`) clones this repo to `~ocs/OCS-Intelligence` and writes a `.env` there (0600) with only `MACMINI_SUDO_PASSWORD` and the Wi-Fi pair. It also copies `inventory.py`'s known-hosts files and makes an SSH key, which every Mac mini accepts through `ocs_authorized_keys` in [`group_vars/macminis.yml`](../../infra/macmini/ansible/group_vars/macminis.yml) (tag `ssh_keys`, on all 29 since 2026-12-08). The NetBird API token stays on laptops, so `health.py` on #0 skips its NetBird column. On #0: `cd ~/OCS-Intelligence && git pull`, then the same commands as below.
- **Monitoring:** [`monitoring.yml`](../../infra/macmini/ansible/tasks/monitoring.yml) (tag `monitoring`) installs Prometheus and Grafana, both on `127.0.0.1` ([ports](../reference/hosts.md#ports)).
  - Prometheus scrapes every Mac mini's node exporter at its reservation (`ocs_metrics_link: wired` since the switch, 2026-12-14) and Ray's metrics through the head's discovery file, with Ray's token. Retention is 90 days.
  - Grafana opens on *OCS Fleet*. The SMC's temperature sensor `applesmc temp20` reads a constant 98 °C on every Mac mini, so temperatures come from `coretemp` only.
  - Grafana's first start takes about 3 minutes (database migrations).
- **Cluster dashboard:** [`dashboard.yml`](../../infra/macmini/ansible/tasks/dashboard.yml) (tags `dashboard` and `monitoring`) runs `ocs-dashboard` on `127.0.0.1:8099` and opens it full-screen at login ([guide](../guides/mastermac-desktop.md#whats-on-the-screen)). The rack layout is `ocs_dashboard_racks` in #0's host_vars.
- **Getting in the first time:** a desktop install has no SSH server. On 2026-12-01 a one-time script did it (fetched with `wget` from silver's cache, then removed): it installed `openssh-server`, made sure user `ocs` exists and is a sudoer, and added the laptop's public key to `~ocs/.ssh/authorized_keys`. After a reflash, do the same by hand.
- **Release:** it was installed as Ubuntu 24.04. [`mastermac-release-upgrade.sh`](../../infra/macmini/mastermac-release-upgrade.sh) upgrades it to 26.04 unattended, as a service that survives SSH drops and its own reboots, logging to `/var/log/ocs-release-upgrade.log`. On success it removes its own unit, script and state, leaving only the log; if it stops on an error it leaves everything for inspection. Afterwards, rerun the playbook on #0, and drop `ocs_apt_packages_skip: [awscli]` from its host_vars (24.04 has no `awscli` package).

## The Ray cluster

One Ray 2.60.0 cluster spans all 31 Mac minis ([`tasks/ray_cluster.yml`](../../infra/macmini/ansible/tasks/ray_cluster.yml), tag `ray`, since 2026-12-15):
- **Head: #0**, systemd unit `ray-head` (`ray start --head --block`, GCS on `192.168.8.10:6379`, dashboard on `127.0.0.1:8265`). It has `--num-cpus=0`, so no tasks land on it: #0 also runs the desktop, Prometheus and Grafana.
- **Workers: #1-#30**, systemd unit `ray-worker`, each pinned to its wired address (`--node-ip-address=192.168.8.<10+N>`). The unit restarts forever, so a worker that boots before the head, or loses it, rejoins by itself. A node whose cable is out drops out of Ray instead of carrying cluster traffic over Wi-Fi.
- **Size:** 120 CPUs (4 per worker, hyperthreads counted), about 306 GiB memory and 131 GiB object store.
- **Token auth:** every node has the head's token in `~ocs/.ray/auth_token` (mode 0600), and `RAY_AUTH_MODE=token` is set for services and shells. A client with a wrong token, or with auth disabled, is refused. The Ray dashboard asks for the same token.
- **Settings** are in [`group_vars/macminis.yml`](../../infra/macmini/ansible/group_vars/macminis.yml) (`ocs_ray_*`). Change them there and rerun `--tags ray`; the units restart when they change.

Use it from any Mac mini (as `ocs`):

```bash
ray status                                   # nodes, CPUs, memory
python my_job.py                             # with ray.init(address="auto") in it
```

A laptop can be a driver only with the same Python minor version and Ray version (3.12, 2.60.0), the token in its own `~/.ray/auth_token`, `RAY_AUTH_MODE=token`, and a wired place on the OCS LAN.

Restart: `sudo systemctl restart ray-head` on #0 (the workers rejoin within about a minute), or `ray-worker` on one node.

## The public Mac mini model

The cluster serves `qwen3.5:4b` in the public API ([`tasks/llm_serve.yml`](../../infra/macmini/ansible/tasks/llm_serve.yml), tag `llm`, since 2026-12-17, [0019](../decisions/0019-mac-mini-model-in-the-public-api.md)):

- **Workers #1-#30:** systemd unit `ocs-llm`, one `llama-server` each on `:8080`. It runs with one slot, 4 threads, an 8,192-token context and thinking off, under `MemoryMax=12G`. The model loads into RAM at start (about a minute on these disks); `/health` answers 503 until it's in.
  - The model is `/srv/ocs-models/Qwen3.5-4B-Q4_K_M.gguf`, checked against its sha256. It's copied from the benchmark copy in `~ocs/models` when present, otherwise downloaded from Hugging Face.
  - The key comes from systemd's `LoadCredential`, never a command line. `ocs-llama-firewall` lets only the wired `.10`-`.40` in.
- **Front door on #0:** Nginx on #0's NetBird IP `100.75.222.204:9000`, site `/etc/nginx/sites-available/ocs-llm`.
  - It takes only `/v1/models` and `/v1/chat/completions`, with the gateway's key (`/etc/ocs-llm/front.key`).
  - It sends each request to the least busy worker with the node key (`/etc/ocs-llm/node.key`).
  - It retries another worker if one can't be reached or is still loading.
  - `ip_nonlocal_bind` lets it start before NetBird is up. Nginx's default site is removed, so nothing of it listens on the LAN.
- **EC2:** the gateway's Mac mini lane (`MACMINI_*`, [configuration](../reference/configuration.md)) allows 30 in flight. LiteLLM lists the model like the others.
- **Change the model:** set `ocs_llm_*` in [`group_vars/macminis.yml`](../../infra/macmini/ansible/group_vars/macminis.yml) and rerun `--tags llm`. Then change `MACMINI_MODEL_ALIAS` and the `litellm.yaml` entry on EC2 to the new alias.
- **Check:** from #0, `for n in $(seq 1 30); do curl -s -o /dev/null -w "$n:%{http_code} " http://192.168.8.$((10+n)):8080/health; done`. Then run `scripts/ocs_ai_check.py` from a laptop, which chats with every public model.

## Run a command on every Mac mini

Ansible does fan-out, from a laptop or from #0 (the control node). For example:

```bash
cd infra/macmini/ansible
uv run --group ansible ansible macminis -m ansible.builtin.command -a "uptime -p"
uv run --group ansible ansible macminis -b -m ansible.builtin.shell -a "systemctl is-active netbird"   # -b: as root
uv run --group ansible ansible 'ocs-intelligence-macmini-1*' -m ansible.builtin.ping                 # #1, #10-#19
```

## Move the head to another machine (for example an iMac)

Everything #0 runs as the head is in the playbook: [`desktop.yml`](../../infra/macmini/ansible/tasks/desktop.yml), [`desktop_look.yml`](../../infra/macmini/ansible/tasks/desktop_look.yml), [`control_node.yml`](../../infra/macmini/ansible/tasks/control_node.yml), [`monitoring.yml`](../../infra/macmini/ansible/tasks/monitoring.yml) and their files. They're switched on by [#0's host_vars](../../infra/macmini/ansible/host_vars/ocs-intelligence-macmini-0.yml). To rebuild the head on a new machine:
1. Install Ubuntu desktop (26.04, like the fleet) with user `ocs` and the fleet's password. Add SSH and the laptop's key by hand, as in "Getting in the first time" above.
2. Give it number 0: the live wallpaper and `ocs-fleet` draw #0 as the head, and the reservations `.10`/`.50` are #0's. Rename the old mastermac to a free number, or retire it.
3. Name it with `--tags hostname -e macmini_number=0`, then point `reservations.py --apply` at its MACs.
4. Run the whole playbook on it from the laptop: `ansible-playbook site.yml --limit ocs-intelligence-macmini-0`. This gives the desktop, the look, the live wallpaper and the cockpit. It also sets up the screen lock with autologin, the control node and monitoring. The four extensions load at its first login.
5. Put its new public key in `ocs_authorized_keys` (the `control` tag prints it) in place of the old one, and run `--tags ssh_keys` on the whole fleet.
6. Run `--tags ray` on the whole fleet. If the new head has no Ray token yet, it makes one, and every worker gets a copy.
7. Not carried over: Prometheus's history (`/var/lib/prometheus`; copy it if wanted), and the Grafana `admin` password, which the next laptop run sets again.

## Wi-Fi watchdog

The BCM4360's `wl` driver gets stuck in two ways. Some machines stopped rejoining after a drop (#7, #18). Others stayed "connected" while the router never answered (#4, #1, #6). Restarting Wi-Fi fixed every case. Power saving is already off on the driver, so that isn't the cause.

[`ocs-wifi-watchdog`](../../infra/macmini/ansible/templates/ocs-wifi-watchdog.sh.j2) (playbook tag `watchdog`) now does that restart by itself:
- **When:** a timer runs it every 2 minutes, each machine at a random offset of up to 60 s, so 29 machines don't ping the router at once.
- **Check:** Wi-Fi is connected, has an address, and the router answers pings over Wi-Fi.
- **Fix:** after 2 failed checks in a row it restarts Wi-Fi: `netplan-wpa-wlp2s0` on the servers, `nmcli device disconnect/connect` on #0. If Wi-Fi stays broken, it restarts again every 5th check. It never reboots the machine.
- **Log:** `journalctl -t ocs-wifi-watchdog`. The health check shows its restarts in the last 24 h (`wifi-fix N`) and flags more than 3.
- **Test the restart path** (have a cable in): `sudo OCS_WATCHDOG_FORCE_FAIL=1 ocs-wifi-watchdog`, twice.

## Health check

Run this regularly, and after any power cut or router change. It needs the laptop on `OCS_Intel`, and it takes about 10 seconds for all 29 (#0–#28):

```bash
python3 infra/macmini/health.py              # #0-#28: one line each, OK or what's wrong
python3 infra/macmini/health.py 3 7 26       # just these
python3 infra/macmini/health.py --fix-wifi   # also restart Wi-Fi where it's broken
```

[`health.py`](../../infra/macmini/health.py) reaches each Mac mini over SSH at its DHCP reservation (Wi-Fi `.50+N`, else wired `.10+N`), using the host key `inventory.py` recorded for that name, and runs one read-only probe. It checks:
- **Wi-Fi:** connected, and the router answers over it.
- **Addresses:** each interface on its reservation.
- **Route:** internet goes out by Wi-Fi; for #25 and #0, by cable when one is plugged in.
- **Services:** no failed units; `netbird`, `mbpfan`, `docker`, `zramswap`, `macmini-autoresume` and `chrony` running.
- **Clock:** synced.
- **Resources:** disk under 85 %, under 85 °C, over 1 GB of memory free.
- **Software:** Ray 2.60.0 imports, no reboot pending, and the FIX-stick setup finished.
- **NetBird:** connected, from the NetBird API with `NETBIRD_API_TOKEN`.

It exits 1 if any machine has a problem.

| It says | Do |
|---|---|
| `unreachable on LAN` | Check power and cable. If NetBird shows it online, it's on the network but not answering at its reservation: rerun `reservations.py --apply` and `networkctl reconfigure`. |
| `Wi-Fi not connected` / `router doesn't answer` | The `wl` driver's stuck states. The watchdog restarts Wi-Fi within about 4 minutes; if it's still reported after that, `--fix-wifi` does the same restart by hand. If Wi-Fi was the machine's only link, plug in its cable first. |
| `clock not synced` | Usually a moment after boot. If it stays, check `chronyc sources`: the playbook's `time` tag sets plain NTP, because the school network blocks NTS. |
| `reboot pending (updates)` | Unattended upgrades installed something that needs a restart. Reboot when convenient: it comes back on Wi-Fi by itself. |

## If something goes wrong

| Symptom | Likely cause | Fix |
|---|---|---|
| "No wl* interface" | The `wl` module didn't build for the running kernel | `dkms status`; `sudo apt install linux-headers-$(uname -r)`; reboot; rerun |
| Wi-Fi task times out | Wrong SSID or password in `.env`, or the 5 GHz signal is weak in the corner | `sudo journalctl -u netplan-wpa-wlp2s0 -b`; fix `.env`; rerun `--tags network` |
| Ansible loses the host after `network` or a reboot | Its address changed mid-run | Rerun: `inventory.py` finds it at the new address |
| Host unreachable mid-run | Your laptop left `OCS_Intel` (Windows may switch Wi-Fi networks) | Rejoin `OCS_Intel` and rerun; the first task repairs an interrupted upgrade |
| A Mac mini is missing from `inventory.py --table` | It's off, has no network yet (FIX stick), or rejects your SSH key | `ssh ocs@<ip> hostname` to see which |
| `sudo: a password is required` | `MACMINI_SUDO_PASSWORD` missing from `.env` | Add it |
| NetBird join skipped | `NETBIRD_MACMINI_SETUP_KEY` empty | Create one (see above) and rerun `--tags netbird` |
