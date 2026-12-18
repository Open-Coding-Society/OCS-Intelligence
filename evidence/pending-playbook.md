---
status: current
last_verified: 2026-10-29
---

# Pending playbook material

The week's work, logged by the people and agents who did it. Each entry is waiting to go into a playbook: the next sprint's, or a new playbook in the current sprint. Playbooks can be edited (freely while `in progress`, and if needed once `done`), but the better route for new work, including answers to an earlier playbook's open items, is to log it here.

**How to add an entry.** Find this week's section (`## Week of YYYY-MM-DD`, the Monday) or start it at the top. Put the entry under the closest category (a `###` heading): `Rigs and hardware`, `Inference and models`, `Gateway and API`, `Networking and access`, `VR`, or `Docs and process`. Give the entry a `####` heading with the date and a short title. Then add a few bullets: what was wrong or asked, what was done, and the result with numbers. Link the proof (usually a dated capture) and any earlier playbook it follows up. Don't add author names. Mark facts the team reported, but nobody captured, as reported. Full rules: [conventions](../docs/conventions.md#pending-playbook-material).

**When it's written up,** the playbook's author moves the entries it covers into the playbook and deletes them here in the same commit.

**Sprint 4 was written up on 2026-10-23.** Its hardware and inference entries moved into [the hardware playbook](./sprint4/2026-10-19-rig-hardware-ninth-gpu-driver-580.md) and [the inference playbook](./sprint4/2026-10-15-inference-on-both-rigs.md). Everything below feeds Sprint 5 ([plan](../docs/project/roadmap.md#sprint-5-plan)).

## Week of 2026-12-14

### Rigs and hardware

#### 2026-12-16: cluster wall display on #0 (`ocs-dashboard`)

- **Asked (team):** "a proper cluster dashboard or use ray dashboard; just something that looks nice", once all 31 were connected.
- **Built:** a custom wall display rather than Ray's dashboard. Ray's needs its token in the browser and lists nodes as a table; it stays a click away.
  - **Centrepiece, a rack wall:** 30 Mac minis drawn six to a rack, plus #0 as the head. Tint is CPU temperature on a 35–100 °C heat scale with a legend. Each tile shows its number, temperature, % busy and live clock speed. Throttling (≥ 95 °C) gets a red outline and "▲ Throttling at … GHz"; a node that doesn't answer gets a dashed outline.
  - **Header:** a one-sentence summary.
  - **Right column:** Ray's CPUs in use, tasks, actors and object store; one-hour charts of fleet CPU and of hottest/average temperature, kept as separate charts with no dual axis, in two colours validated for colour-blind separation on the dark surface; and a node-by-time temperature strip.
  - **Style:** Catppuccin Mocha like the desktop, with IBM Plex Sans Condensed (`fonts-ibm-plex`).
- **How it runs:**
  - `ocs-dashboard` is a stdlib Python service (`DynamicUser`, localhost `:8099`). It queries Prometheus: node exporter for up/temperature/load/clock/memory/fan/network, Ray's metrics for nodes, CPUs, tasks and actors. Ray IPs map back to Post-it numbers.
  - The first snapshot is embedded in the page so it paints at once; after that it polls every 5 s, and range queries are cached for 60 s.
  - Firefox kiosk with its own profile opens it at login; the cockpit no longer autostarts. Tag `dashboard`.
- **Checked:**
  - Rendered in Firefox on #0 against live data: 31 of 31 answering, 31 in Ray, 120 CPUs idle. The strip showed an earlier load spike.
  - Rendered again with made-up load, a throttling rack and a down node, to check those states. That fixed a wrapped label that overflowed its tile.
  - Deployed with `failed=0`; the kiosk on the monitor polls about every 5 s.
- **Assumed:** racks hold #1–#6, #7–#12 and so on. Not checked in the room; `ocs_dashboard_racks` in #0's host_vars fixes it.
- **Then made the wallpaper** (team: "is there a way to make this the wallpaper"):
  - The page has a wallpaper view (`/?wallpaper`): no clock or footer, compact tiles, and the middle column kept clear for GNOME's lock-screen clock. GNOME's code places that clock centred, starting a third of the way down.
  - Every 30 s, `ocs-wallpaper` renders the wallpaper view with headless Firefox (about 8 s and 2 s of CPU per render; the team said CPU on #0 doesn't matter) into `cluster-wallpaper.png`. Desktop and lock screen point at that file. If the render fails, it draws the ring map into the same PNG.
  - **Lock-screen blur found:** GNOME 50's unlock dialog blurs its background itself (radius 90, brightness 0.65). blur-my-shell's lock-screen `blur=false` just hands that back, so the 2026-12-08 note "lock screen shows the map unblurred" was wrong. Fix: blur-my-shell takes over the lock screen with a pipeline that has no effects (`pipeline_ocs_clear`, added to its `pipelines` with the defaults kept).
  - The kiosk no longer opens at login, since the desktop itself shows the dashboard. The dock still opens the live page.
  - Checked: the live PNG on #0 is the dashboard view and redraws about every 30 s. **Not seen:** the lock screen itself (GNOME refuses remote screenshots); a look at the monitor while locked would confirm the sharp background and where the clock lands.
- **2026-12-17: faster lock screen, plain desktop that reacts to the mouse** (team: "make it redraw more frequently" and "something more clean for the home screen … reacts to mouse movement"):
  - **Redraw every 5 s.** Starting Firefox for each picture took ~8 s, so `ocs-lockscreen-render` keeps one headless Firefox open on the page and asks for a screenshot over WebDriver BiDi (Firefox's built-in automation protocol; stdlib WebSocket client, no new packages): ~0.05–0.15 s per picture, ~500 MB of memory. `ocs-wallpaper` now only sends the node notifications and draws the ring map if the picture goes 2 minutes stale.
  - **Desktop:** plain background plus our own GNOME extension, `ocs-field` (a dot grid that lights up around the mouse). The first version made ~1,100 styled widgets and rebuilt them on every unlock; it was rewritten as one painted grid plus 220 animated dots, kept loaded (paused) on the lock screen. A rounding bug that kept the glow's fade-out running at 60 fps was found by measuring and fixed. Measured on #0: 0% while still, ~10% of a core while the mouse moves.
  - **Found while measuring:** after each unlock gnome-shell runs at 100% of a core for ~13 s. It happens with every extension off and with the renderer stopped, so it's GNOME's own unlock work on this GPU, not ours. Left alone.
  - **Login lock fixed:** after the reboot the team asked for, autologin didn't lock. GNOME ignored the lock sent 8 s after login. `ocs-screen-lock` now asks again every 5 s until logind reports the session locked (checked: locked 10–14 s after a fresh login, three times).
  - Rebooted #0 on request (Ray idle first); everything came back: autologin, Ray 31/31, Prometheus, Grafana, the dashboard.
  - **Not seen:** the lock screen and the dots on the real monitor (GNOME refuses remote screenshots).


### Networking and access

#### 2026-12-17: the cluster reachable from outside the school network
- **Asked (team):** "i want the network to be accessible externally like not just on the school network". They chose all four parts: the dashboard on a URL, the whole OCS LAN over NetBird, more people on NetBird, and the Mac mini LLM in the public API. Then: dashboard behind the OCS sign-in; teammates get Mac minis + LAN only; the LLM model to be picked from the scored evals.
- **Already true before:** operator laptops in `outbound-only` reached every Mac mini on any port over NetBird. The gap was everything that isn't a NetBird peer (router, LAN addresses), people without NetBird, and EC2 (no policy to any Mac mini).
- **Dashboard on #0's NetBird IP** (tag `dashboard`, `ocs_dashboard_netbird: true` in #0's host_vars): `ocs-dashboard` listens on `127.0.0.1` and `100.75.222.204` (a systemd drop-in; `IP_FREEBIND` so it starts before `wt0` is up), never `0.0.0.0`, because the LAN is shared. The page's `fetch("/api/state")` became relative so it works under a path. Checked: 200 from a laptop over NetBird; refused on `192.168.8.10:8099` from #0 itself.
- **NetBird** (`acl.json`, `apply.py apply`, then `check`: matches):
  - Groups: `ocs-head` (#0 only), `ocs-team` (teammates, added in the dashboard), `ocs-lan` (a resource group: `192.168.8.0/24`).
  - Network `ocs-lan`: resource `ocs-lan-subnet` `192.168.8.0/24`, routing peer #0, masquerade on.
  - Policies: `gateway-to-head` (EC2 → #0 TCP 8099, 9000), `team-to-macminis` (ocs-team → Mac minis, all), `people-to-lan` (outbound-only + ocs-team → ocs-lan).
  - **Narrowed the same day, after review:** the whole `/24` included the rigs (`.112`, `.213`) and the DHCP pool (other groups), while the team asked for teammates to get "Mac minis + LAN only", not the rigs. Now `people-to-lan` is operators only (edited with a direct API `PUT`, because `apply.py` never edits policies). Teammates get `team-to-lan` → `ocs-lan-team`: resources `192.168.8.0/26` + `192.168.8.64/27` (`.0`-`.95`, the router and every Mac mini reservation). `apply.py check`: matches. A test now checks that no teammate resource contains `.112`, `.213` or `.100`-`.249`. Nobody was in `ocs-team` yet.
  - `apply.py` learned networks (check + create). acl.json's `outbound-only` list now matches the live group: it already had Adi's and Nikhil's Macs (`Adis-MacBook-Pro.local`, `adi-mac`, `Nikhils-Mac`), added in the dashboard earlier. They keep full operator access.
  - Checked from the laptop off the LAN: `netbird networks ls` shows `192.168.8.0/24` selected; router ping ~10 ms, its admin page 200, `ssh ocs@192.168.8.13` → `ocs-intelligence-macmini-3`.
- **EC2 Nginx** (`llm-relay`; backup `llm-relay.bak.20261217T190733Z`): `/cluster/` → `http://100.75.222.204:8099/`, behind the same `auth_request` as Open WebUI, with its own login redirect back to `/cluster/`. GET only, request headers not passed on (the OCS cookie stays on EC2), cached 5 s with `proxy_cache_lock` (`/etc/nginx/conf.d/ocs-cluster-cache.conf`, cache in `/var/cache/nginx/ocs-cluster`). `nginx -t` ok, reloaded.
  - Checked: `/cluster` → 301 `/cluster/`; signed out → 302 to the OCS login with `returnTo=/cluster/` (HTML) or 401 (script); signed in as the test account → page 200 (59 KB), `/cluster/api/state` 200, 31 of 31 up. `/` and `/healthz` unchanged.
  - **Not checked:** how the page looks in a browser without IBM Plex (it falls back to Ubuntu Sans / system-ui); no browser was available here.
- **Teammates:** guide section [Work on the cluster from home](../docs/guides/netbird-access.md#work-on-the-cluster-from-home-teammates). Invites by email with auto-group `ocs-team`; no setup key shared. Nobody invited yet (no emails given).
- **Mac mini model in the public API** ([0019](../docs/decisions/0019-mac-mini-model-in-the-public-api.md), proposed). The model came from the [scored sweep](./captures/2026-12-17-macmini-model-sweep.md): **Qwen3.5-4B** (`qwen3.5:4b`), the best single-node model (78% HE+). Pairs are 2-3× slower per stream and depend on RPC.
  - **Model file:** already on all 30 workers from the benchmark (`~ocs/models`). sha256 identical on all 30 and equal to Hugging Face's `X-Linked-Etag` (`00fe7986…ef11a4`). Copied to `/srv/ocs-models`.
  - **Tag `llm`** ([`tasks/llm_serve.yml`](../infra/macmini/ansible/tasks/llm_serve.yml)):
    - On the workers, `ocs-llm`: llama-server, 1 slot, 4 threads, `-c 8192`, `--cache-ram 0 -ctxcp 2 -lm dio`, `--reasoning off`, `MemoryMax=12G`, key via `LoadCredential`.
    - On #0, Nginx on `100.75.222.204:9000`: the gateway's key in, the node key out, least connections, and a retry on connect errors or 503.
    - Keys are made once on #0 in `/etc/ocs-llm/`.
  - **First run:** `nginx -t` failed with "could not build map_hash": the key line is longer than the 64-byte bucket. Fixed with `map_hash_bucket_size 128`.
  - **Rollout:** #0 and #1 first, then `-f 30` on all: `failed=0`, `unreachable=0`. About a minute later all 30 `/health` returned 200. The front door refused a request without the key (401), and a direct completion returned `print(s[::-1])` at 11.2 tok/s prompt and 5.0 tok/s generation.
  - **EC2** (backups `*.bak-20261217T192244Z` / `litellm.yaml.bak-macmini-20261217T192244Z`):
    - The live gateway code matched the repo (sha256), so the new `config.py`, `lanes.py` and `main.py` went in as they are.
    - `gateway.env` got `MACMINI_*`. The key went from #0 to EC2 without being printed; the session log was checked and doesn't contain it.
    - `ocs-gateway` restarted ("Mac mini lane: … inflight=30 key=set"), then `ocs-key-service`.
  - **Live `litellm.yaml` drifted from the repo before this change:**
    - Rig 2's model there is `qwen4:35b-a3b`, from a 2026-12-15 change ([audit](./captures/2026-12-16-qwen4-rig2-audit.html)), not `qwen3.6:35b-a3b`.
    - The repo's per-user tracking settings (`user_header_mappings`, `disable_end_user_cost_tracking: false`) aren't live.
    - Only the `qwen3.5:4b` entry was added to the live file. The rest was left as found, to be settled separately.
  - **Checked end to end:** `scripts/ocs_ai_check.py`, all passed. Open WebUI and the public `/v1/models` list `inkling2-mini:26b, bonsai2.5:27b, qwen4:35b-a3b, qwen3.5:4b`, and a chat to each returns 200. A public streaming request to `qwen3.5:4b` gave its first token in 2.2 s and 52 chunks in 12.9 s.
  - **Not done:** load test through the public path. #0 is a single point of failure (dashboard, LAN route, front door). No Prometheus scrape of `ocs-llm --metrics` yet.

#### 2026-12-14: Mac minis on the GS348 switch; wired is now the main link (decision 0016)
- **Wiring (team):** every Mac mini (#0-#28) is cabled into the NETGEAR GS348, with one cable to the router.
- **Link check, all 29:** each wired port came up at **1000 Mb/s full duplex**, with zero receive/transmit/CRC errors. Every Mac mini was still on its reservation (wired `.10+N`, Wi-Fi `.50+N`).
- **What was wrong:** 27 of 29 still had Wi-Fi as the main link (metric 100, wired 200). Only #0 (NetworkManager) and #25 (silver, `host_vars` override) preferred the cable. The Wi-Fi metric also wins the `192.168.8.0/24` route, so even traffic to another Mac mini's *wired* address left over Wi-Fi (`ip route get 192.168.8.13` on #2: `dev wlp2s0`). Measured #2 → #3 wired address: **35 Mb/s**.
- **Fix:**
  - `group_vars/macminis.yml`: `ocs_wired_metric: 100`, `ocs_wifi_metric: 200` for everyone. Silver's override was dropped as redundant.
  - Applied with `--tags network`, #2 first (wired default route at metric 100, Wi-Fi still reaching the router at 200), then the other 26 (`failed=0`, `unreachable=0`). #0 left as is.
  - `health.py` now expects the default route on the cable wherever there's a wired address (the `{0, 25}` exception list is gone), and on Wi-Fi only when the cable is out.
- **Results:**
  - #2 → #25 after the fix: **941 Mb/s**.
  - **14 pairs at once** (#1→#2 … #27→#28, iperf3, 10 s): every pair 939-941 Mb/s, **13.16 Gb/s in total**. The switch is non-blocking, as expected.
  - #0 → #14: 939 Mb/s, ping 0.29-0.57 ms; #0's internet goes over the cable.
  - `health.py`: every network check passes on all 29. The only flag is "reboot pending (updates)" on 23 of them (kernel/library updates from unattended-upgrades).
- **Monitoring:** #0's Prometheus now scrapes the wired addresses (`ocs_metrics_link: wired`, `--tags monitoring`): 28 of 29 up.
- **#27 dropped off** at 09:56 (wired, Wi-Fi and NetBird at once) while the team was working on power cables for #29/#30. Nothing was being run on it at the time. Power suspected; to check.
- **#27 came back** (team): wired main link at 1 Gb/s with the new metrics; its power cycle also cleared its pending updates. #20 also showed a fresh boot without being rebooted by us (likely the same cable work).
- **Pending-update reboots** (team-approved): 22 Mac minis (#1-#9, #11-#15, #17-#19, #22-#24, #26, #28) with the Ansible `reboot` module. Started five at a time; the team asked for all at once partway, so the last two went together. All came back. `health.py` afterwards: **29 of 29 OK**, all 29 wired links at 1000 Mb/s full duplex.

#### 2026-12-14: #29 and #30 flashed and set up (FIX stick + remote NetBird join)
- **Flash and FIX stick (team):** both installed from the autoinstall stick; the FIX stick (built 2026-12-01) then ran the playbook on each machine. The autoinstall itself needs no NetBird key (offline install).
- **What failed:** the FIX stick's NetBird key (`NETBIRD_MACMINI_STICK_KEY`, 14 days) expired at 10:10 PST, mid-batch. Both machines ran every step up to `netbird up`, which failed ("setup key is invalid"); #30 gave up after 5 tries and #29 kept retrying.
- **Fix (remote, nothing typed at the machines):** a new NetBird key limited to 2 uses and 1 day (`apply.setup_key("ocs-macminis", days=1, uses=2)`). We reached both machines through #0 (`ssh` with #0 as the jump host, using the laptop key from the ISO), ran `netbird up` with the key in a root-only file that was deleted afterwards, reset the try counters and restarted `ocs-bootstrap`. Both then finished on their own: `DONE as ocs-intelligence-macmini-29` (11:27) and `-30` (11:31), Ray check `result 285`.
- **Addresses:** #29 wired `.215`, Wi-Fi `.242`, NetBird 100.75.64.167; #30 wired `.162`, Wi-Fi `.232`, NetBird 100.75.244.67. These are DHCP leases, not the planned reservations yet.
- **Gaps:** the stick's playbook is from 2026-12-01, so it has no Wi-Fi watchdog, monitoring or `ocs_authorized_keys` (#0's key isn't on them yet). A normal Ansible run from #0 or the laptop will add them.
- **Lesson:** the FIX stick's 14-day key can run out mid-batch. Check its expiry before a batch, or plan to join NetBird remotely.
- **Full playbook from #0:** #0's control-node key added to both by hand (laptop key, through #0), then `site.yml --limit ocs-intelligence-macmini-29,ocs-intelligence-macmini-30` from #0: `failed=0`, `unreachable=0` on both.
- **Counted as in use:** `health.py` `FLEET` is now #0-#30, #0's `ocs_metrics_nodes` is `range(0, 31)` (`--tags monitoring` on #0: `failed=0`), and `ocs-fleet`/the static wallpaper no longer mark #29/#30 out of use by default.
- **health.py on #0 afterwards:** 29 of 31 OK; #29 and #30 "unreachable on LAN (.79 / .39)", because they're still on DHCP leases, not reservations.
- **Reservations (team-approved):** `reservations.py --apply` run from #0 (laptop not on the LAN). #0 needed `sshpass` (installed) and the Flint's host key (checked against the laptop's: same ED25519 fingerprint, then added to #0's `known_hosts`). The router password went into #0's `.env` only for this run and was removed afterwards. Preview: no clashes. Applied: `ocs_mm29_*` `.39`/`.79`, `ocs_mm30_*` `.40`/`.80`; backup `/root/dhcp.backup-2026-12-14-105127` on the router.
- **Moving to the new addresses:** a backgrounded `networkctl renew` didn't run (nothing in the networkd log). `sudo networkctl reconfigure <iface>`, one link at a time over the other link, moved each one at once: #29 → `.79`/`.39`, #30 → `.80`/`.40`.
- **Result:** `health.py` on #0: **31 of 31 OK**; Prometheus on #0: **32 of 32 targets up**.
- **Still to do:** point Ray at `.10+N` and start the head on #0.

## Week of 2026-12-07

#### 2026-12-15: Ray cluster on all 31 Mac minis (head #0, workers #1-#30)
- **Asked (team):** with #29/#30 on the switch, "ray time": one Ray cluster over the wired switch.
- **Built** ([`tasks/ray_cluster.yml`](../infra/macmini/ansible/tasks/ray_cluster.yml), tag `ray`, [guide](../docs/operations/set-up-mac-minis.md#the-ray-cluster)). Decision 0013 listed "a Ray head node and worker units" as follow-up work; this is it.
  - `ray-head` on #0 and `ray-worker` on #1-#30: systemd units running `ray start --block` as `ocs`, `Restart=always`, no `PrivateTmp` (Prometheus/Grafana read `/tmp/ray`).
  - The head has `--num-cpus=0` (#0 also runs the desktop, Prometheus and Grafana) and the dashboard on `127.0.0.1:8265`.
  - Every node is pinned to its wired address (`--node-ip-address=192.168.8.<10+N>`); without the pin, Ray could pick NetBird's `wt0`, `docker0` or Wi-Fi.
- **Token auth (Ray 2.60):**
  - Every node had its *own* token: `ray_check`'s local test clusters each made one, most at mode 644. The head's (made 2026-12-01, also Prometheus's copy) now goes to every node at 0600, as a file, never on a command line.
  - Ray 2.60's `ray start` turns token mode on when a token file exists, but CLI clients (`ray status`) only send it with `RAY_AUTH_MODE=token`. A bare `ray status` on #0 got `InvalidAuthToken`. Fix: `RAY_AUTH_MODE=token` in the units and in `/etc/environment` on every node.
  - Checked: a wrong token and `RAY_AUTH_MODE=disabled` are both refused by the head; the dashboard gives 401 without the token, 200 with it.
- **Ansible snag:** the two tasks that read the head's token (`delegate_to` #0, `run_once`) came back UNREACHABLE when run from #10. `group_vars`' `HostKeyAlias={{ inventory_hostname }}` is filled in with the *original* host, so the connection to #0 checked #0's key under #10's name. It had worked from #1 only because an SSH control connection to #0 from a minute earlier was reused. Fix: those tasks set `HostKeyAlias` to the head's name.
- **`ray_check` fixed for nodes in the cluster:** a bare `ray.init(num_cpus=2)` would attach to the running cluster and fail. It now checks for `ray-head`/`ray-worker` and then connects with `address="auto"` and pins its tasks to the node.
- **Result:** 31 nodes, 120 CPUs (4 per worker), 306 GiB memory, 131 GiB object store.
  - 120 SPREAD tasks landed on 30 distinct workers.
  - A 1 GiB object moved node to node at **117 MB/s** (three pairs), the full gigabit line rate.
  - FP32 matmul (1024², NumPy, one thread per task): one task 74 GFLOP/s. Per node: 75 at 1 task, **145 at 2 tasks, 143 at 4 tasks**, so the hyperthreads add nothing for dense math. Cluster total about **4.3 TFLOP/s**.
  - **Recovery:** #7 rebooted (back in 92 s) and rejoined by itself. `systemctl restart ray-head` on #0: every worker's `ray start --block` exited, systemd restarted each once (`NRestarts=1` on all 30), and within about a minute `ray.nodes()` showed 31 alive and no dead records.
  - Prometheus on #0 scrapes Ray's metrics from every node (Ray's discovery file, with the token).
  - #0's `ocs-fleet` and wallpaper were still the old copies that marked #29/#30 out of use (committed 2026-12-14 but never deployed); `--tags desktop` deployed them, and all 31 now show as in Ray.

### Inference and models

#### 2026-12-15: first LLM benchmark on the Mac mini cluster (Qwen3.5-4B), running overnight
- **Asked (team):** "do one small model on its own ... to see if this system even is good" before any big ones; then "benchmark overnight".
- **Model:** Qwen3.5-4B Q4_K_M (unsloth GGUF, 2.74 GB, sha256 checked against Hugging Face), downloaded once to silver (`/srv/ocs-models`, ~4 MB/s on the school uplink) and served to the nodes from silver over the switch (`ocs-model-http`, temporary, `:8091`). The 27B / 35B-A3B / Flash-Next downloads were started and then stopped on the team's request; only the 4B was kept.
- **llama.cpp b13335** prebuilt CPU release on #1-#30 (tag `llama`, pinned by sha256; it loads the Haswell CPU backend and includes `ggml-rpc-server`).
- **Overnight job** on #0 (`~ocs/bench-2026-12-15/`, `run.log`; started 10:45, detached): copy the model to #1-#30; `llama-bench` (2 vs 4 threads) and `llama-batched-bench` (1/2/4/8 parallel) on #1; `llama-server` on all 30 (2 threads, 4 slots, API key, wired address only); load tests from #0 at 1, 4 and 8 clients per node, then a 20-minute soak with temperatures and clock speeds logged every minute. Results to be read and written up 2026-12-16.
- **Results** ([capture](./captures/2026-12-16-macmini-qwen35-4b-benchmark.md)):
  - One node: prompt processing about 13 tok/s, generation about 4.6 tok/s per stream and about 5.75 tok/s with 4 in parallel. 2 threads match 4.
  - The cluster: **129 tok/s** with 1 client per node and **152 tok/s** with 4, with 0 errors. The good answer quality is in the capture.
  - The first 4- and 8-client runs were invalid: aiohttp's default cap of 100 connections starved #26-#30. They were rerun with no cap.
- **Thermals:** 15 nodes hit 95-100 °C and throttled to 1.5-2.1 GHz with the fan at its 4,800 RPM maximum, about 20% slower than the cool nodes (about 75-85 °C, 2.8 GHz). This is airflow or thermal paste, not fan control.

#### 2026-12-16: tuning tests, a second research round, and the overnight model runs
- **Research** (four tracks plus the measurements; report outside the repo at `~/CSH/research/reports/Big models on Mac mini cluster.md`):
  - On these CPUs, speed follows *active* parameters, not file size.
  - Mixture-of-experts models with about 3B active (Qwen3.6-35B-A3B on a 2-node RPC pair) should run about as fast as the 4B.
  - Qwen3.8-27B (dense) works out to about 0.7 tok/s.
  - Flash-Next's 28.8 GB engram table is one tensor (`per_layer_token_embd.weight`, checked in the GGUF header). It can't be spread over nodes, so it is read from the host's disk.
- **Disks:** every Mac mini has a 5,400 RPM laptop HDD, not an SSD (`lsblk`). Models are loaded into RAM (`-lm dio` for llama-server, `-lm none` for llama-bench).
- **Firewall:** `ocs-llama-firewall` (tag `llama`): only the cluster's wired addresses reach ports 8080/8081/50052/50053, and loopback is allowed. `ggml-rpc-server` has no authentication. NetBird adds its own `wt0` accept rule into the table.
- **Tuning matrix on #13** (llama-bench, tok/s):
  - Qwen3.5-2B Q4_0: repack off → on took generation from 9.4 to **11.6** and prompts from 23 to **31.5**.
  - Qwen3.5-4B Q4_K_M: repack made little difference (5.0 → 5.2).
  - 4 threads add 4-12% to prompt speed and nothing to generation. Flash attention: no effect.
  - A 4-token batch costs 1.8× one token on the 2B and 2.3× on the 4B.
- **RPC plumbing (2B):** 11.7 tok/s on one node; 8.9 tok/s with the layers on an RPC partner. That's about 25% overhead, so RPC is only for models that don't fit on one node.
- **Turbo off on hot #21:** no gain (4.7-4.9 tok/s either way; mean 87-90 °C, about 2.6 GHz).
- **Incident (job-runner bug), 12:08-14:40:**
  - The runner's GGUF-header reader asked silver for the first 8 MB, but `python -m http.server` ignores `Range` and sent the whole 18 GB file. The reader held it in memory: 6.2 GB RSS on #0.
  - #0 then thrashed: zram swap full, load 40, sshd too slow to answer.
  - Found through #0's node exporter over NetBird. The laptop had also left the OCS LAN, and its NetBird session had expired and was renewed with SSO.
  - Fixed: the process was killed and the reader now reads at most 8 MB. #0 recovered (13.4 GB available).
- **Dry run caught a second bug:** b13335's `llama-server` has no `--no-mmap`. The overnight servers use `-lm dio` instead.
- **Downloads** to silver, capped to about 5 MB/s in school hours, more after 16:30 (timer):
  - Qwen3.5-2B Q4_0, LFM2.5-8B-A1B Q4_0, Gemma 4 E2B Q4_0 and gemma-4-26B-A4B IQ4_NL.
  - Qwen3.6-35B-A3B IQ4_NL: swapped from IQ4_XS, which AVX2 doesn't repack.
  - Qwen3.8-27B and Flash-Next.
- **Overnight runner** on #0 (`~ocs/jobs-2026-12-16/`):
  1. Small models one per node on all 30 workers.
  2. 35B-A3B on 15 RPC pairs plus a 20-minute load soak.
  3. gemma-26B-A4B pairs.
  4. 27B pairs.
  5. Flash-Next on silver plus 8 RPC workers, allowed to fail.

  Each model writes solutions to all 542 HumanEval+ and MBPP+ problems. They are saved and scored later in a sandbox, so no model-written code runs on the cluster. Servers run under `systemd-run` with `MemoryMax` and no swap.
- **Research report** (four tracks plus today's measurements): kept outside the public repo at `~/CSH/research/reports/Ray on old Mac minis.md`; its "apply now" settings are not applied yet (to check against Ray 2.60's code first).
- **Overnight, first results** (`~ocs/jobs-2026-12-16/run.log`, `overnight-summary.jsonl`). All runs used the 542 HumanEval+ and MBPP+ problems, with 2 slots per endpoint; scoring comes later.

  | Model | Setup | Done | Errors | Time | Cluster tok/s |
  |---|---|---|---|---|---|
  | Qwen3.5-2B Q4_0 | 30 nodes | 542/542 | 0 | 8.9 min | 277 |
  | Qwen3.5-4B Q4_K_M | 30 nodes | 542/542 | 0 | 18.9 min | 118 |
  | LFM2.5-8B-A1B Q4_0 | 30 nodes | 542/542 | 0 | 16.2 min | 358 |
  | Gemma 4 E2B Q4_0 | 30 nodes | 542/542 | 0 | 19.7 min | 267 |
  | Qwen3.6-35B-A3B IQ4_NL | 15 RPC pairs | 486/542 | many | about 30 min, then failed | 46 |
  | gemma-4-26B-A4B IQ4_NL | 15 RPC pairs | 542/542 | 0 | 80.9 min | 45 |

- **35B-A3B pairs OOM-killed.** Between 18:05 and about 18:15 every pair host's `llama-server` grew to the 13.5 GB `MemoryMax` and was killed by the kernel (`oom-kill`; on #1 the peak was 13.1 GB at 40 min). The cap worked as intended: nodes were killed, not frozen.
  - Cause: llama-server keeps a prompt cache of up to 8 GB by default (`--cache-ram 8192`) and up to 32 context checkpoints per slot (`-ctxcp`). Unrelated batch prompts never reuse either.
  - Fix: every server now runs with `--cache-ram 0 -ctxcp 2`.
  - Phase D (27B) was restarted with the fix, followed by a rerun of the 35B-A3B (the 56 problems left, then the load soak) and Flash-Next (`overnight2.py`, from 21:13).
- **The rest of the night:**
  - Qwen3.8-27B: 15 pairs, HumanEval+ 164/164 in 77 minutes, 0 errors, 9.2 tok/s across the cluster.
  - Qwen3.6-35B-A3B: finished its remaining 56 problems, then a 24-minute soak at **43.5 tok/s, 0 errors**, so the cache fix holds.
  - Qwen3.8-Flash-Next: loaded on silver + 8 RPC workers in 42 minutes (94 GB read from silver's disk through a 13 GB cap), then ran at 1.2 tok/s and did 59/164 problems in its 3-hour slot, with 0 errors.
- **Scored 2026-12-17** in a bubblewrap sandbox on the operator laptop: `evalplus 0.3.1`, no network, no home directory.

  | Model | Setup | HumanEval+ | MBPP+ | Cluster tok/s |
  |---|---|---|---|---|
  | Qwen3.5-2B | 30 nodes | 50.6% | 42.3% | 277 |
  | LFM2.5-8B-A1B | 30 nodes | 40.9% | 50.3% | 358 (answers often cut off) |
  | Gemma 4 E2B | 30 nodes | 70.1% | 53.7% | 267 |
  | Qwen3.5-4B | 30 nodes | 78.0% | 63.5% | 118 |
  | Gemma 4 26B-A4B | 15 pairs | 92.7% | 75.7% | 45 |
  | Qwen3.6-35B-A3B | 15 pairs | 89.0% | 77.2% | 43.5 |
  | Qwen3.8-27B | 15 pairs | 90.2% | not run | 9.2 |
  | Flash-Next | silver + 8 | 96.6% (59 problems) | not run | 1.2 |

  The two MoE pairs match the dense 27B's quality at about 5× its throughput. Full table and method: [capture](./captures/2026-12-17-macmini-model-sweep.md).
- **Cleanup:** all model servers are stopped. Silver's `ocs-model-http` is stopped. Four leftover `http.server 8099` copy servers (on #7, #9, #11, #13, left when the first overnight run was stopped mid-copy) were killed. The models stay on silver (`/srv/ocs-models`, 144 GB) and on the nodes' `~/models`.

#### 2026-12-10: Inkling 2 Mini Worker A cutover

- Replaced Qwen on Rig 1 Worker A with Unsloth Inkling 2 Mini UD-IQ4_XS; its SHA-256 matched `374970bf6f151fc50da49419751c3e77b82e373a3b9445ded617bd386cd12163`. The deleted Qwen file was recovered from the running process, verified against its original SHA-256, and retained for rollback.
- Worker A uses the separate upstream llama.cpp b13107 runtime, four GTX 1070s and an initial 8192-token context. The first buffer allocation failed on CUDA; llama.cpp retried without pipeline parallelism and loaded successfully. Its systemd drop-in caps host memory.
- A direct 2+2 request returned 4. On EC2, the admission gateway and LiteLLM lane alias changed to `inkling2-mini:26b`; the public model list retained Bonsai and Rig 2. A public 3+4 request returned 7 and a public streaming request returned a complete answer. The first direct request measured 0.74 prompt and 2.04 generation tokens/s; this single cold request does not establish representative throughput.
- Bonsai’s worker and configuration were left unchanged. Shared routing was restarted for the alias change. The previous routing files and Qwen model remain available for rollback. Context capacity, speed, and broader coding quality remain to be measured.


#### 2026-12-10. Inkling context expansion

- Expanded Worker A from 8,192 tokens to the limit listed in the [API model table](../docs/reference/api.md). The worker uses an 8-bit key and value cache and a prefill microbatch of 128. The launch retried without pipeline parallelism and reported one healthy slot. [Worker configuration](../infra/rig/ocs-llama-a.service.d/90-inkling.conf)
- A direct completion returned the expected text and reached a normal stop. The packaged VS Code extension advertises 30,720 input tokens and reserves 2,048 for the response.
- A direct 8,281-token request processed the full prompt and generated 64 tokens in 582.59 seconds. It reached the test's output limit before producing visible text. The worker remained healthy on 2026-12-11 with one 32,768-token slot and zero service restarts.

### Rigs and hardware

#### 2026-12-07: the mastermac (#0) gets its desktop look, a live cluster wallpaper and a cockpit

- **Asked (team):** a clean, good-looking desktop for #0, function first, set up as the head and UI for the Mac mini cluster once the 48-port switch arrives. Everything saved in the repo.
- **Machine:** Mac mini (Macmini7,1), i5-4278U, Iris 5100 (Haswell), 16 GB, 1080p monitor over HDMI. Ubuntu 26.04.1, GNOME Shell 50.1 on Wayland.
- **Approach:**
  - Keep GNOME and stay native: Yaru dark, GNOME's orange accent, Inter and JetBrains Mono. No GTK theme hacks, which break libadwaita apps.
  - Catppuccin Mocha with peach as the accent everywhere else: Ghostty (from apt, the default terminal), starship, fastfetch, btop, tmux, fzf.
  - Four shell extensions, pinned to extensions.gnome.org version tags; each one's `metadata.json` was checked for `"50"`:
    - Blur my Shell: static blur, panel and dock only, so the Haswell iGPU stays idle for the Ray head.
    - Just Perfection.
    - Vitals: no public-IP lookups.
    - Space Bar.
  - Desktop icons are off. All of it is in `tasks/desktop_look.yml` and `files/desktop/` (tag `desktop`).
- **Cluster functions:**
  - `ocs-fleet`: a live table of every node's wired and Wi-Fi ping, plus Ray membership from the local dashboard API. Stdlib only, read-only, no SSH.
  - `ocs-cockpit`: tmux with `ocs-fleet` and `btop`. It opens at login, maximized.
  - A Ray Dashboard launcher.
  - Keys: Super+Enter, Super+Shift+Enter, Super+1–4.
- **Wallpaper:** a star map of the cluster (#0 in the middle, #1–#30 on a ring). An animated video loop was tried and dropped: the team preferred the map because it represents the real system.
  - The map is now live. A user timer runs `ocs-wallpaper` every minute. It redraws only when a node's state changes, and sends a desktop notification when a node drops or comes back.
  - A node shows as down only after 2 probes in a row miss. The first live run had shown one Wi-Fi node down for a single missed ping.
  - GNOME 50's background cache watches the file. A test with its monitor flags saw `deleted`, `created`, `changes-done-hint` on each atomic replace, so the screen repaints.
- **Result:**
  - Playbook on #0: `failed=0`, and a rerun gave `changed=0`.
  - The timer runs (`Result=success`); the wallpaper reads `27/28 up · ray off` at its first run.
  - Ghostty starts on the iGPU with no OpenGL errors.
  - `ocs-fleet --once` from the laptop: 29/29 up.
  - Offline tests in `tests/test_mastermac_desktop.py`.
  - Guide: [the mastermac's desktop](../docs/guides/mastermac-desktop.md).
- **Not yet seen:**
  - The extensions load at the next login of `ocs` (Wayland can't restart the shell in place).
  - GNOME's Screenshot API refused a remote capture ("Screenshot is not allowed"), so a photo of the screen is still needed.
- **Approved by the team (2026-12-07), done 2026-12-08 (next entry):**
  - Log `ocs` out and back in on #0 so the extensions and cockpit load, then check them over SSH.
  - Fan-out commands from #0 to every node: an SSH key from #0 on all nodes, plus `clush`. The nodes have no UI and get functional tools only, no ricing.
  - Prometheus (and Grafana) on #0, scraping the nodes' existing `prometheus-node-exporter`.
  - A screen lock on #0.
- **Repo note:** a parallel session's commit (`b71ea37`) swept in the first video render (about 19 MB). `55611d0` removed it, but it stays in public history unless the team rewrites it.

#### 2026-12-08: the mastermac (#0) as the cluster head: screen lock, Ansible control node, Prometheus and Grafana

- **Relogin:** someone signed in at the monitor at 09:48. All four extensions showed `ACTIVE`, and the cockpit had autostarted (Ghostty attached to tmux `cockpit`).
- **Screen lock** (team: autologin with a lock, 10 min idle):
  - A remote lock turned the monitor off about 2 s in and back on about 26 s later. It then stayed on, showing the lock screen. This was tested twice.
  - GNOME's own idle lock is tied to `idle-delay`, which is pinned to 0 so the screen never blanks. So a user timer, `ocs-idle-lock`, reads Mutter's idle time every 30 s and locks through logind at 10 min. GNOME's D-Bus `Lock` locked but timed out, which is why logind is used.
  - GDM autologin is on, and an autostart locks about 8 s after an automatic login (`Service=gdm-autologin` only). After a power cut, the map, cockpit and timers come back by themselves behind the lock. The lock screen isn't blurred, so it shows the live map.
  - Idle path tested with a 1 s limit: locked, then unlocked remotely in 3 s. The 10-minute lock then also fired on its own.
  - **Autologin tested** (GDM restarted while #0 sat locked and idle): it came back as a `gdm-autologin` session and locked itself. The cockpit and both timers started. The four extensions were active once unlocked, and the new session had no JS errors.
  - **Lock blanks the monitor:** with nobody touching #0, GNOME fades the lock to black and keeps the monitor off (watched for 90 s). The earlier "back on at ~26 s" came from activity during those tests.
    - An idle inhibitor (`gnome-session-inhibit --inhibit idle`) didn't help: off after 11 s.
    - Mutter's `ResetIdletime` is test-only.
    - A 1-pixel virtual mouse nudge through `/dev/uinput` woke it, but gnome-settings-daemon blanked it again 30 s later.
  - **Team choice: keep the lock screen lit.** `ocs-lockscreen-keepalive` (root, python3-evdev) nudges every 20 s while logind's `LockedHint` is set. Tested: the monitor stayed on for 70 s locked.
  - The team noticed the lock during these tests and signed in at the monitor; the tests weren't announced in advance.
- **Fan-out:** Ansible already does this, so `clush` was dropped. #0 became a control node instead (team: sudo and Wi-Fi secrets only, no NetBird API token):
  - repo clone, `.env` (0600), known-hosts files, and its own SSH key;
  - `ocs_authorized_keys` pushed to all 29 (`--tags ssh_keys`, `changed=1` on each).
  - From #0: `ansible macminis -m command -a "uptime -p"` answered on all 29, and `health.py` gave 29 of 29 OK. #10 had rebooted 6 minutes before; the team said some Mac minis may be rebooting.
- **Monitoring:**
  - Prometheus 2.53 (Ubuntu) and Grafana 13.3.2 (apt.grafana.com), both on `127.0.0.1`.
  - Ubuntu's Prometheus unit has `PrivateTmp`/`ProtectHome`, so a drop-in turns `PrivateTmp` off for Ray's `/tmp/ray` discovery file, and Ray's token is copied to `/etc/prometheus` (0640).
  - First scrape: 28 of 29 node exporters up (#16 down, likely one of the reboots). Ray's 3 targets were stale, from the 2026-12-07 test head's discovery file, which was removed.
  - Grafana provisions *OCS Fleet* (home, 15 panels; every query returns data), *Node Exporter Full* (vendored, Apache-2.0) and 8 Ray dashboards (from the test head's session).
  - Grafana's first start took about 3 min of database migrations, so the password step now waits up to 10 min.
  - **Finding:** `applesmc temp20` reads 98 °C on every Mac mini, so the dashboard and Vitals use `coretemp` package temperature only (hottest CPU then 53 °C).
  - A repeat run of `desktop,monitoring,control,ssh_keys` gave `changed=0`.
- **Head moves are written down** (team: an iMac may become the head): [set up the Mac minis](../docs/operations/set-up-mac-minis.md#move-the-head-to-another-machine-for-example-an-imac).
- **2026-12-14: lock fixed after it locked every ~10-30 s during use** (team report):
  - **Cause:** Mutter's idle counter (`org.gnome.Mutter.IdleMonitor`), which `ocs-idle-lock` read, didn't register real input on #0. Two seconds apart it read 650 s and then 6,410 s, minutes after someone unlocked by typing. So every 30 s check saw "idle over 10 min" and locked again.
  - **Fix:** one root service, `ocs-screen-lock` (python3-evdev), replaces the idle-lock user timer, the autostart lock and `ocs-lockscreen-keepalive`, and the playbook removes those.
    - It reads the keyboard and mouse devices directly (Chicony HP Business Slim Keyboard, PixArt USB Optical Mouse; rescanned every 30 s) and locks after 600 s with no event.
    - It locks once after an automatic login, only for a session under 2 min old, so a restart doesn't lock anyone.
    - It keeps the lock screen lit with 1 px virtual-mouse nudges, which it doesn't count as input.
  - The idle timer was stopped first, live, so #0 could be used straight away.
  - **Also:** Just Perfection's pinned `version_tag` 74466 returned 404 on extensions.gnome.org, which failed the `desktop` tag at the download step (also the one-off failure on 2026-12-08). The three extension zips #0 runs are now kept in `files/desktop/extensions/` (GPL, unchanged) and installed from the repo.
  - **Space Bar dropped:** its repository declares no licence, so it can't be redistributed, and GNOME 50 shows workspaces itself.
  - Deployed with `failed=0`. A real idle-lock cycle wasn't watched: nobody touched #0 during a 30 s input count.
- **To do later** (team, 2026-12-08):
  - **Switch day (GS348):**
    - set `ocs_metrics_link: wired` in #0's host_vars and rerun `--tags monitoring`;
    - start the Ray head on #0 from a login shell (`/etc/profile.d/ocs-ray-head.sh` sets `RAY_PROMETHEUS_HOST`/`RAY_GRAFANA_HOST`), then check the wallpaper, `ocs-fleet` and Grafana show Ray nodes;
    - when #29/#30 get power cables, add them to `ocs_metrics_nodes` and drop them from `OCS_FLEET_OUT` (`ocs-fleet`, `ocs-wallpaper`).
  - **Optional:**
    - Firewall the node exporters (`*:9100` on every Mac mini, open to the whole OCS LAN) so only #0 can scrape them.
    - Add the rigs to Prometheus (GPU exporter, llama-server `/metrics`); the blueprint plans this, and the rigs are reachable over NetBird only.
    - Scrub the ~19 MB video blobs from `b71ea37` out of git history. The team leans towards leaving them; only do it when no other session is pushing to `main`.
  - **Check:** #16 was down at Prometheus's first scrape (2026-12-08, likely a reboot); confirm it's back with `health.py 16` or on the OCS Fleet dashboard.

### Inference and models

#### 2026-12-07. Rig 2 InferSSD release comparison

- Two baseline runs on native InferSSD `261203.454` used Qwen3.8 Flash Next IQ4_XS, a 12,288-token context, `q8_0` KV cache, Flash Attention, and prefetch depth 64. Each run passed all three Python AST checks. Median time to first visible token was 38.24 s for a short edit, 94.0 s for a file-context edit, and 33.12 s for the same-conversation follow-up. The follow-ups reused 398 of 433 prompt tokens.
- Built `261207.551` (`8a454e5`) on WSL for Pascal `sm_61` and the non-AVX Celeron. It passed both coding runs but median decode fell from 1.24 to 0.89 tok/s on the short edit, 1.27 to 0.85 tok/s on the file-context edit, and 1.23 to 0.88 tok/s on the follow-up. Restored `261203.454` and verified streamed generation and both worker health checks. [Upstream release](https://github.com/wici-ai/inferssd/releases/tag/261207.551)
- On `261203.454`, disabling prefill lookahead increased the file-context read count from roughly 31.0 to 33.7 GiB and increased completion time from 106.9 to 109.6 s. At 768 MiB of host headroom, the same case took 101.1 s to show its first token and 117.3 s to finish. Kept lookahead enabled and 1,024 MiB headroom. Each setting comparison used one complete set of coding cases.
- Set `LLAMA_ARG_REASONING=off` in the launcher so plain coding requests start with visible output. The request's `chat_template_kwargs.enable_thinking` can override that default. Verified the live process environment, 12,288-token slot, and both worker health checks before saving the launcher. A fresh streamed request with the default settings returned the expected Python function in 82.8 s, with the first visible token at 78.7 s and zero reasoning chunks.
- Changed the launcher to `serve` and kept the existing Docker port mapping on host loopback. From Rig 2, `/v1/models`, a 12,288-token `/slots` response, and a streamed completion returning `4` passed. Direct requests to port 8080 on the Rig 2 LAN and NetBird addresses failed from the host. WSL independently reached the existing NetBird health endpoint and failed to connect directly to port 8080. [API access](../docs/guides/netbird-access.md#use-the-rig-2-inferssd-api)
- Installed OpenCode `2.4.5` system-wide on WSL and verified it as the regular user. The coding session was skipped under the 30-minute time limit.

#### 2026-12-07. Coding quality check and private request options

- A fresh request on the current Qwen3.8 Flash Next model correctly repaired a Python lower-bound function for duplicate keys. The default returned its first visible token in 56.0 s and completed in 72.9 s without hidden reasoning. This was one coding fixture.
- The same prompt with `reasoning_effort=low` consumed its 84-token output budget on reasoning, ended with `finish_reason: length`, and returned no visible fix after 151.3 s. The wrapper defaults to 512 output tokens to leave more room for a visible answer.
- At 512 output tokens through the WSL wrapper, low effort returned the correct replacement line plus an explanation, which failed the fixture's answer-only format check. First visible text arrived at 182.4 s and the stream finished at 244.7 s. This run used the wrapper's default sampling and prompt caching, so its timings are not a matched comparison to the fresh baseline.
- A 32-token thinking cap with an 84-token total budget produced 32 reasoning chunks and completed in 50.6 s. It returned the original buggy comparison. The cap is opt-in because shorter reasoning can trade away correctness.
- A 128-token thinking cap with a 192-token total budget returned the correct replacement line in inline Markdown code. First visible text arrived at 114.9 s and the stream finished at 123.4 s. The fixture's initial grader rejected the inline backticks, so the replacement was checked after stripping them. The speed and correctness results cover one fixture.
- Added per-request reasoning effort to the [private request wrapper](../docs/guides/netbird-access.md#use-the-rig-2-inferssd-api). Offline tests verified model discovery, the reasoning field, and routing public API credentials only to the public request path.
- Enabled local SSH forwarding on Rig 2 and verified `/v1/models` and `/health` through the authenticated WSL tunnel. The direct NetBird address still rejected connections to port 8080, and the orchestrator health endpoint remained reachable.

## Week of 2026-11-30

### Inference and models

#### 2026-12-03: Rig 2 `inferssd` inspection

- Read-only inspection of `ocs-intelligence-rig2` over NetBird SSH ([capture](./captures/2026-12-03-rig2-inferssd-inspection.md)).
- Docker container `inferssd-systemd` (`inferssd-img`, `inferssd 0.1.5`) is running `inferssd-server` on **GPU 0** (GTX 1080 Ti, 11,094 / 11,264 MiB VRAM), serving `Qwen3.8-Flash-Next-IQ4_XS` (91 GiB, 3 shards) with `--context 8192` via `/root/start.sh` in `pts/0`.
- `ocs-llama.service` (`qwen3.6:35b-a3b`, `--ctx-size 524288`, port `8081`) and `ocs-orchestrator.service` (`:9000`) remain active, with `worker.env` pinned to **GPUs 1–8** (8 × GTX 1070) instead of all 9.
- Open items: `inferssd-server` binds `127.0.0.1:8080` inside the container's bridge network (so host `127.0.0.1:8080` port forwarding returns empty), and `/dev/sda2` is at 90% (24 GiB free).

#### 2026-12-04. Rig 2 InferSSD coding tuning

- Tested the same `Qwen3.8-Flash-Next-IQ4_XS` checkpoint on the GTX 1080 Ti using native InferSSD `261203.454`. The [saved launcher](../infra/rig2/inferssd-start.sh) configures 12,288 context, `q8_0` for keys and values, Flash Attention, and 1 GiB of host headroom. Verified the context in `/slots`, the KV formats in `server.log`, and a valid chat completion on container loopback.
- Ran one fresh Python function prompt and one Python refactor per configuration at temperature zero with reasoning and prompt reuse disabled. Prefetch depth 64 completed them in 89.46 s and 109.10 s. Depth 16 completed them in 86.39 s and 110.41 s. Both configurations returned the expected Python ASTs. Kept depth 64 because the difference across the pair was below 1%.
- Tested `ngram-simple` at depth 64. The fresh function passed in 76.38 s with zero drafts reported. The refactor was incomplete at its 170 s deadline after taking 109.10 s without drafting. Kept plain decoding.
- Primed the cache with a 401-token coding turn, kept the original messages and answer, and appended a short follow-up. With `cache_prompt` enabled, 403 of 431 prompt tokens were reused and first-token latency was 24.85 s. With `cache_prompt` disabled for the same follow-up, first-token latency was 95.84 s. Both returned the expected answer. Results are from one run per case.

### Gateway and API

#### 2026-12-02. Student keys and usage on EC2

- Added the [key-service deployment](../docs/operations/deploy-ec2.md) with pinned LiteLLM and PostgreSQL images, individual keys, and permanent legacy mappings. Per-key quotas remain deferred.
- The local Nginx, LiteLLM, PostgreSQL, and synthetic rig stack verified usage for two new keys and two legacy values across the three model routes. Fixture responses reported 17 input and 5 output tokens per completed request. The privacy check found no fixture prompts, replies, or client-supplied IDs in the final configuration's usage rows.
- Verified queue keepalives, 429 with `Retry-After: 15`, and slot release on disconnect. The PostgreSQL restore retained the legacy keys and the blocked test key's status. EC2 and rig cutover remain pending.

### Networking and access

#### 2026-12-04: Open WebUI sign-in through OCS accounts, design notes (nothing deployed)

- **Asked:** can people sign in to Open WebUI with their OCS (pages/Flask/Spring) login instead of a separate Open WebUI account? API keys were turned on in Open WebUI's admin panel the same day (reported).
- **Found in the code** (`Open-Coding-Society/flask`, `spring`, `pages` at their default branches on 2026-12-04):
  - In production, Flask sets `jwt_python_flask` and Spring sets `jwt_java_spring` with `Domain=.opencodingsociety.com`, `Secure` and `SameSite=None`. Browsers already send both cookies to `ai.opencodingsociety.com`.
  - Flask `GET /api/id` returns the signed-in user (`uid`, `name`, `email`, `role`, `limited`) and checks the token's `token_version`. Flask sign-in is required for every account, while Spring is optional and guests have no Spring account, so Flask is the one to verify against.
  - Flask's `_email` is not unique and can be `"?"`. Open WebUI accounts should be keyed on `uid`, not email.
  - The `pages` login page honours `?returnTo=`, but `safeReturnPath` only allows the same origin. Sending people back to `ai.` needs one small change in the `pages_intelligence` fork: allow the exact origin `https://ai.opencodingsociety.com`.
- **Proposed design:** EC2 Nginx `auth_request` calls a small verifier on EC2. The verifier forwards the cookie to Flask `/api/id` and returns the uid and role as headers. Nginx then sets Open WebUI's trusted-header variables (`WEBUI_AUTH_TRUSTED_EMAIL_HEADER`, plus the name and groups headers) and always overwrites them. Requests carrying `Authorization: Bearer` (Open WebUI API keys) skip the check, and the header is set empty. No Flask or Spring fork is needed.
- **Blocker found:** trusted-header auth is only safe if nothing but EC2 Nginx can reach Open WebUI. Today `infra/rig/open-webui.sh` publishes `-p 3000:8080` on every interface (including the rig's LAN address). The NetBird `outbound-only-to-infra` policy allows all ports, and `rigs-to-rigs` is still in place. Any of those paths could forge the header. The port has to be locked to EC2 before the variable goes on.
- **Built (same day):** the team picked this design ([0017](../docs/decisions/0017-open-webui-sign-in-with-ocs-accounts.md), `proposed`). `webui_auth/` plus 20 offline tests, the Nginx `auth_request` block in `infra/ec2/llm-relay-nginx.conf`, the `ocs-webui-auth` unit and env template, and the Rig 1 port 3000 firewall (`infra/rig/open-webui-firewall.sh` and its unit). In `pages_intelligence`, branch `ai-login-return` allows `returnTo=https://ai.opencodingsociety.com`, with 6 login-return tests and all login system tests passing. The upstream PR is still to be opened.
- **Port 3000 locked to EC2 (same day):** after the change, the laptop could no longer reach Rig 1 `:3000` over NetBird or the LAN (both answered 200 before). The public site still answers 200 through EC2 ([capture](./captures/2026-12-04-open-webui-port-3000-lockdown.md)). The laptop's NetBird SSH needed WSL `eth0` MTU raised from 1280 to 1500 first: the known direct-P2P trap.
- **Keys decided (same day):** students will get their LiteLLM key from their OCS account through a `/account/key` endpoint on EC2 and a card on the `pages` profile. Open WebUI keys were weighed and rejected: no way for a service to make keys for students, and no per-student limits. Open WebUI moves to EC2 and turns its own API keys off ([0018](../docs/decisions/0018-ocs-linked-litellm-keys.md), `proposed`). Work starts 2026-12-05, when EC2 access is available.
- **2026-12-07, EC2 staging:** EC2 has about 4.7 GB of memory and 13 GB of disk free. Open WebUI's slim image (559 MB, compared with 7.16 GB for the rig's `:main`) is pulled and its compose file is staged, but it isn't started. `ocs-webui-auth` is running on `127.0.0.1:9101` and reaches Flask, but Nginx doesn't use it yet ([capture](./captures/2026-12-07-open-webui-ec2-staging.md)). The data copy and the switch-over were blocked when NetBird SSH sign-in started failing.
- **2026-12-07, switch-over:** `ai.opencodingsociety.com/` now serves Open WebUI on EC2 behind OCS sign-in. The old data, users and chats were copied over, and the model list was fixed for non-admins (`BYPASS_MODEL_ACCESS_CONTROL`). The forged-header and API-key paths were tested before and after the switch ([capture](./captures/2026-12-07-open-webui-ec2-cutover.md)). The pages `returnTo` change is in [pages#2149](https://github.com/Open-Coding-Society/pages/pull/2149), opened from `pages_intelligence` `main`.
- **2026-12-07, student keys:** `GET /ocs/key` now makes and returns each signed-in student's LiteLLM key, and `POST /ocs/key/regenerate` replaces it. Both run in `ocs-webui-auth` behind Nginx `/ocs/`, with 29 offline tests. On EC2, a real LiteLLM key was made, listed all 3 models, and was refused after revocation. Public checks: no cookie → 401, the pages-origin preflight is allowed with credentials, another origin gets no CORS, and `regenerate` without the pages origin → 403. The pages profile card is next.
- **2026-12-07, profile card:** [pages#2149](https://github.com/Open-Coding-Society/pages/pull/2149), from `pages_intelligence` `main`, now also adds an OCS AI card to `/profile`. It shows the key made by `/ocs/key` (hidden until Show), with Copy, Make a new key, the base URL, the models, a coding-agent snippet and an **Open OCS AI chat** button. It appears only when `ocs_ai_url` is set in `_config.yml`. It has 5 new tests, and the existing profile and login tests pass. After a local `make build-current` with the services stubbed, it rendered at 1280 px and 390 px.
- **2026-12-07, full image:** the switch from `v0.11.4-slim` to `v0.11.4`, which adds document upload (RAG) and voice, with `mem_limit` raised from 2g to 3g, was started on EC2 as a detached `systemd-run` job (`owui-switch-full`) at 19:14 UTC. It rolls back to slim by itself if the new container isn't healthy within 5 minutes, and logs to `/root/owui-switch-full.log`. The result hasn't been checked yet. `OCS_ADMIN_UIDS=toby` is confirmed as the admin account; the user's personal uid stays a regular user.
- **2026-12-08:** the full image came up healthy, and the slim image is deleted. EC2 has 8 GB free (85%) ([capture](./captures/2026-12-08-open-webui-full-image.md)). pages#2149 is merged and live. A least-privilege IAM policy for growing the root volume is in [`infra/aws/`](../infra/aws/ocs-agent-ec2-disk-policy.json).
- **2026-12-08:** the full image came up healthy, and the slim image is deleted. EC2 has 8 GB free (85%) ([capture](./captures/2026-12-08-open-webui-full-image.md)). pages#2149 is merged and live. A least-privilege IAM policy for growing the root volume is in [`infra/aws/`](../infra/aws/ocs-agent-ec2-disk-policy.json).
- **Decided:** guest (`limited`) accounts get no OCS AI, `toby` is the only admin, and Open WebUI runs under compose on EC2.
- **2026-12-08, production test as `toby`:** Flask sign-in, then `ai.opencodingsociety.com` with the cookie → 200 (no login redirect). Open WebUI sign-in made `toby@users.ai.opencodingsociety.com` with role admin and all three models. `/ocs/key` made a key and returned the same key on the next call, and that key worked on `/v1/models` and a `/v1/chat/completions` (200). After Flask logout, `/ocs/key` → 401.
- **2026-12-08, EC2 disk:** grew 50 GB gp2 → 75 GB gp3 online, after taking snapshot `snap-01ccd8a5d313f43c0`. `/` now has 32 GB free (57%) ([capture](./captures/2026-12-08-ec2-disk-grow.md)). This used `aws login` (temporary console credentials), so the IAM user policy in `infra/aws/` wasn't needed.
- **2026-12-08, wrap-up:** Open WebUI's arena model was turned off through the loopback admin path (`ENABLE_EVALUATION_ARENA_MODELS` `True` → `False`). Now only the three OCS models are listed. Operations doc: [Open WebUI and OCS sign-in](../docs/operations/open-webui.md). The student guide now sends students to the profile card for their key.
- **2026-12-08, follow-ups done:** daily EBS snapshots (keep 7) and nightly SQLite copies; per-key limit of 2 requests at once (14 keys updated); arena model and the two disabled Open WebUI connections removed; Rig 1's old Open WebUI stopped and its firewall removed; NetBird `rigs-to-rigs` deleted and `gateway-to-rigs` limited to 9000. Afterwards a chat to each of the 3 models passed ([capture](./captures/2026-12-08-backups-and-rig-cleanup.md)). The new `scripts/ocs_ai_check.py` runs the full check as the `.env` test account.
- **Waiting on the team:** review decisions 0017 and 0018, and decide whether LiteLLM should count Open WebUI chats per user (that reverses the data policy's "no client-supplied user IDs"). No uptime alert, per the team. Snapshot `snap-01ccd8a5d313f43c0` can be deleted after 2026-12-15.

### Docs and process

#### 2026-12-01: Capstone pages on `pages` brought up to date, with flow visuals

- **Why:** the capstone pages in `Open-Coding-Society/pages` were last changed on 2026-11-17. They still said Phase 3 was "one Mini verified" and that the rack runs Ollama. The teacher asked for UI visuals of the setup flows.
- **Phase 3, rewritten in place** (same permalink): provisioning done, no compute yet. It has:
  - a step rail, USB 1 (autoinstall) → USB 2 (FIX stick) → Ansible on the machine → laptop checks, with the hands-on steps highlighted
  - one machine's timeline (cable ~12 min, DONE ~17 min)
  - a fleet board by Post-it number
  - an SVG of the room's network
  - a "what broke and what fixed it" table
  - the 3D-printed racks, shown as in progress
  - the compute work that comes next
- **New Phase 2 update page (11/30):** Bonsai on one GPU, the context trials up to 81,920 tokens, and the coding-agent clients.
- **Overview:**
  - a "where it stands" section (December 1)
  - a live request-path SVG, with the Mac mini pool dashed as not yet in the path
  - a change log since 2026-11-17
  - a progress-against-the-vision table
  - phase statuses and Ollama references fixed
- **Checked:** built locally and screenshotted at 1280 px and 390 px, in the default and Light themes. The capstone system tests pass. Numbers are cited from this repo at commit `217e25e`. No serials, IPs or keys are on the pages.
- **For the team to confirm** (listed in the PR): no Phase 4 page yet, and Team 2's role now names the Mac mini pool.
- **PR:** [Open-Coding-Society/pages#2114](https://github.com/Open-Coding-Society/pages/pull/2114), from the `pages_intelligence` fork's `main`.

## Week of 2026-11-16

### Rigs and hardware

#### 2026-11-17: Download cache on silver finished and measured

Follows the 2026-11-13 entry below.

- **Silver rerun** (`--limit ocs-intelligence-macmini-25`): `ok=65 changed=6 failed=0`. Wired is now silver's main link (`default via ... enp3s0f0 ... metric 100`, Wi-Fi metric 200). Ray test still `result 285`.
- **Cache contents, checked on silver:**
  - all 89 locked wheels in `/srv/ocs-cache/wheels` (242 MB)
  - `wheels/READY` equals the sha256 of `cluster-requirements.txt` (`ab44ae99…`)
  - `apt-cacher-ng` and `ocs-cache-http` active
  - `ocs-apt-proxy` returns `http://192.168.8.35:3142`, and silver's own upgrade went through it (8.7 MB cached so far, from `security.ubuntu.com`)
- **Speed:** the Ray wheel (79 MB) downloaded to the operator laptop, which is on Wi-Fi:
  - from silver: 1.65 s (48 MB/s)
  - from PyPI: 8.09 s (9.8 MB/s)
  - About 5×, and silver's downloads stay off the shared internet link. A wired Mac mini should be faster still (not measured; needs a second wired machine).
- **First stick run (mac26, still serial-named, found as #26 from the table):** two bugs, both fixed:
  - `run.sh` called `uvx`, but the stick carries only the `uv` binary (`uvx` is a separate file in uv's release). It now calls `uv tool run`, which does the same.
  - The `uv` copied from the stick was corrupted: same size (37,597,160 bytes), different sha256 (`805df19e…` instead of `8a70db72…`), and it crashed with `Inconsistency detected by ld.so`. The other 18 kit files matched. The Downloads copy and silver's copy were fine, so the damage happened on the USB stick, most likely when it was pulled before Windows finished writing. Now `make_stick.py` writes `SHA256SUMS`, and `bootstrap.sh` checks it, and that `uv` runs, before changing anything. On a mismatch it stops and says to re-copy and eject properly.
  - mac26 itself was fixed remotely: the fixed `run.sh` copied in, `uv` replaced from silver's cache (`/uv/uv`, hash matches), the service restarted. Its setup then ran on its own, with apt going through silver's cache.
- **mac26 finished the stick flow on its own:** it upgraded through silver's cache (179 packages; the cache grew to 360 MB), renamed itself `ocs-intelligence-macmini-26`, rebooted into kernel 7.0.0-30, and resumed (`reboot 1; setup carries on after boot`). It went on through Python and NetBird to the Wi-Fi step.
- **mac26 DONE** at 11:33, about 20 minutes after its setup started at 11:13 (including the reboot): `ocs-intelligence-macmini-26`, NetBird `100.75.176.246`, Ray `result 285`. `secrets.env` deleted, `ocs-bootstrap` inactive. That's the first machine fully set up by the stick.
- **Reservations:** `reservations.py --apply` added #26 (`.36` wired, `.76` Wi-Fi) and #27 wired (`.37`; its Wi-Fi MAC only exists once the `wl` driver loads). Backup `/root/dhcp.backup-2026-11-17-105852`, all entries verified. `networkctl reconfigure enp3s0f0 wlp2s0` moved mac26 to `.36`/`.76`.
- **mac27 DONE** at 11:50, about 17 minutes after it started (faster than mac26, with more of the upgrade in silver's cache): `ocs-intelligence-macmini-27`, NetBird `100.75.182.79`, Ray `result 285`, secrets deleted. On 2026-11-18 its Wi-Fi reservation was added (`.77`; backup `/root/dhcp.backup-2026-11-18-104143`) and it was moved there. #25–#27 are now all on their reserved addresses: `.35`/`.75`, `.36`/`.76`, `.37`/`.77`.
- **Cabling:** an 8-port gigabit switch is now uplinked to the Flint for the batches. Silver stays on the router (reported).
- **Serial readings:** every serial ends in `G1J1`, the model code for this Mac mini, so the third character of a three-character reading is always `G`. Corrections:
  - #27 read `6ER`, really `…06EG1J1`. It showed as `#?`; it was given its number on the machine before its reboot, and the table was fixed.
  - #28 `5CG` confirmed.
  - #24 is `NNG`.
  - Alternate rows were added where a reading is still unsure: #0 `DZ6`/`DZG`, #22 `406`/`40G`, #32 `CYG`/`LYG`. A serial that doesn't exist matches nothing.
  - Re-read later that day: #0 is `DZG`. #22 is `90G` or `40G`, and #32 is `CYG` or `LYG`; both keep two rows until the machines show their real serials.
- **Plan for the rest:** batches of 6 on the switch (1 port is the uplink, 1 spare). Per batch:
  1. Re-copy the stick if it was rebuilt, and eject it properly.
  2. Cable each machine to the switch, run the stick, and pull it.
  3. Wait about 20–30 minutes.
  4. `inventory.py --table` until every machine shows a number and Wi-Fi.
  5. `reservations.py --apply`.
  6. Move the batch to its reservations (reboot, or `networkctl reconfigure`).
  7. Free the switch ports for the next batch.

**2026-11-19: Wi-Fi comes up right after the reboot, so the cable can come out early.**
- **Why:** a fresh install has no Wi-Fi driver (mac27's dpkg log: kernel 7.0.0-30, and no `wpasupplicant`, `dkms`, `gcc` or `broadcom-sta-dkms` until the playbook installs them), so each machine needs Ethernet until Wi-Fi is up. Wi-Fi used to come up in the last step, which held a switch port for the whole ~17 min run. mac27's timeline: driver built 11:43, reboot ~11:45, `DONE` 11:50.
- **Change:** `site.yml` now runs `network` right after `base` and `hostname`, before `cache`, `python` and `netbird`. `network.yml` pings the router over Wi-Fi. From the stick, it then prints `OCS setup #N: Wi-Fi is up (…). You can UNPLUG THE ETHERNET CABLE now` to the machine's screen.
- **Tested:** the network step on mac27 (push mode, Wi-Fi only). The Wi-Fi ping passed and nothing changed. The screen message was rendered once on mac27. Not yet tested end to end on a fresh machine: the next batch is that test.
- **New batch flow:** with 8 ports and ~12 min of cable per machine, it's a rolling swap. When a screen says unplug, pull that cable, and the port goes to the next machine.

**2026-11-19: power cut. #25 and #27 recovered on their own; #26 is dead hardware; openipmi masked.**
- **Recovered:** the router and the Mac minis were power-cycled. mac25 came back at 10:24 and mac27 at 10:45, both on their own, through the power-on-after-outage setting. Both were back on Wi-Fi with NetBird connected. That makes mac27 the first stick-built machine to pass a power cut. Its health check: Ray 2.60.0 and Python 3.12.15 in `/opt/ocs/venv`; services active; 38 °C idle.
- **#26 is dead hardware, not a stick problem.** NetBird last saw it 2026-11-18 19:01 UTC, a day before the power cut. Plugged into the switch, its wired port sent the router not one frame (no DHCP request, no bridge entry for `38:C9:86:56:ED:1A`), and the user found it doesn't boot and gives the monitor no signal. Evidence it isn't the stick: mac27 was built by the same stick the same day and came back after the power cut. Parked; to look at later. Its reservations (`.36` / `.76`) and NetBird peer are left in place.
- **openipmi:** the one failed unit on both machines. `prometheus-node-exporter-collectors` pulls in `ipmitool`, which brings `openipmi`, which looks for server-board IPMI hardware a Mac mini doesn't have. `base.yml` now masks it. It was masked by hand on #25 and #27, and both now show 0 failed units.

**2026-11-19: FIX sticks written by a script that can only touch a small USB stick; C: is off limits to the agent.**
- **Script:** `infra/macmini/copy_to_stick.ps1` writes to one drive only, and only if Windows reports it as removable, on USB, not a boot or system disk, and 10 GB or smaller. It labels the drive `FIX`, deletes the stick's own files, copies the kit, checks every file's SHA256 and ejects. `-DryRun` checks and lists without changing anything. It reads the kit from the repo's `infra/macmini/build/stick`, never from C:.
- **First two sticks:** two 7.5 GB "USB DISK 2.0" sticks (D: and E:). D: held the old 11/17 kit and E: was empty; Windows showed neither labelled FIX. Each got a dry run, then the real run: labelled, copied, 24 of 24 files verified, ejected (Windows shows "No Media").
- **Agent guard:** a Claude Code PreToolUse hook (`~/.claude/hooks/guard-disks.py`, operator-local) blocks:
  - formatting, partitioning and raw device writes
  - any command naming C:
  - writes to any other drive unless it passes the same USB-stick checks
  It blocks if the hook itself crashes, and was tested with 19 cases. On the user's instruction (2026-11-19), the agent never touches the host disk.
- **The old copy** of the kit in the user's Downloads folder is no longer updated; the user can delete it. The stick kit now lives only in `infra/macmini/build/stick`.

**2026-11-30: fleet check. 19 Mac minis set up; #13 and #14 finished from the laptop; the stick's NetBird key has expired.**
- **Done by the stick (2026-11-20):** #8, #9, #12, #15, #16, #17, #19, #20, #21, #22, #23, #24 and #28, about 3–4 min each after the reboot. Also done: one machine whose serial (`…0E0…`) isn't in the table, so it still has its serial name. Before that: #25 (laptop) and #27 (stick).
- **#13:** failed at `uv pip sync` from silver's wheelhouse (exit 2, after 56 s of downloads). Its wired link had dropped once that boot, most likely the cable pulled mid-download.
- **#14:** failed at `netbird up` with `DeadlineExceeded`, five times. NetBird connected later on its own.
- **Fix for both:** a push run from the laptop with `--tags python,netbird,ray_check`, using the non-expiring laptop key. Result: NetBird `100.75.173.65` (#13) and `100.75.215.154` (#14), and the Ray check passed (285). Their leftover `secrets.env` was removed by hand.
- **Not answering:** #18 (NetBird last seen 2026-11-26). The `…0BT…` machine (serial name, NetBird peer exists, last seen 2026-11-30) answers on neither wired nor Wi-Fi. Not yet set up, or not found: #7, #10, #11 and #29–#32. #26 is dead hardware.
- **Stick key expired 2026-11-28** after 19 of 33 uses. Any machine set up from the sticks now fails at NetBird. The sticks need a new key and to be re-copied.
- **#7 (serial `…0BT…`; the Post-it was read as `…0BF…`) set up fine on 2026-11-20 (`DONE` 12:33), then lost Wi-Fi on 2026-11-27 14:39.** It dropped from `OCS_Intel`, and its one attempt to rejoin failed with `CTRL-EVENT-SSID-TEMP-DISABLED … reason=WRONG_KEY`. After that `wpa_supplicant` made no further attempts, only `REGDOM-CHANGE` lines every ~8 s, for three days. Signal was -32 dBm.
- **It wasn't the password.** The router's `OCS_Intel` key fingerprint matches `.env`, and #8 and #21 rejoined normally on 2026-11-27 and 2026-11-29.
- **Fix:** with #7 on its cable, `systemctl restart netplan-wpa-wlp2s0`; it rejoined in seconds (`.128`). It was also renamed `ocs-intelligence-macmini-7` (host and NetBird), and its real serial was added to the local (gitignored) table as an alternate row for #7.
- **Risk:** any machine whose Wi-Fi hits this has no network until someone plugs in a cable. #18 (NetBird last seen 2026-11-26) may be the same case.
- **#10 had a misread serial.** Its Post-it reading in the table didn't match the machine (confirmed by the team). It set up fine on 2026-11-20 and kept its serial name only because the table missed it. It's now renamed `ocs-intelligence-macmini-10` (host and NetBird, `100.75.240.5`), and its real serial was added to the local table as an alternate row. So #7 and #10 both ran the stick successfully.
- **#18 had the same stuck Wi-Fi as #7.** One failed rejoin on 2026-11-26 05:12 (`TEMP-DISABLED`), then no more attempts; NetBird last saw it that day. With a cable plugged in, `systemctl restart netplan-wpa-wlp2s0` brought it back on `OCS_Intel` at `.249`. The Wi-Fi watchdog is deferred (team, 2026-11-30).
- **#29–#32 are out of use**, for lack of power cables (team, 2026-11-30). The fleet in use is #0–#28, without #26 (doesn't boot). Twenty are set up: #7–#10, #12–#25, #27, #28. Not set up yet: #0–#6 and #11.
- **Serials in the public repo:** two full serials had slipped into this log (#26's on 2026-11-17, #7's on 2026-11-30) and were removed. Older commits still contain serials from the early serial-based hostnames; purging them would mean rewriting public history, which is left to the team.

**2026-11-30: serial guard, new stick key, sticks re-copied.**
- **Serial guard:** `scripts/githooks/no_serials.py` runs as `pre-commit` (the lines a commit adds) and `commit-msg`. It blocks anything shaped `C07R` + 8 characters, and any serial from the local table, in any case. Two placeholders are allowed: the test's fake serial and the history-scrub marker. Turn it on once per clone with `git config core.hooksPath scripts/githooks` (`AGENTS.md`). Tested: a probe file and a probe message with a runtime-built fake serial were both blocked, and there's a unit test.
- **New stick NetBird key:** `ocs-macminis (14 days)`, 12 uses, for the 8 machines left (#0–#6, #11). Written straight into `.env` as `NETBIRD_MACMINI_STICK_KEY`, never printed. The kit was rebuilt, and two sticks were re-copied with `copy_to_stick.ps1` (24 of 24 files verified, ejected). Sticks not re-copied still hold the expired key.
- **#11** ran the stick, but the router has seen no DHCP from it on either link. Not diagnosed yet.
- **#21 dropped off the LAN** after 2026-11-20; probably the stuck-Wi-Fi case.
- **#21 was never offline (correction).** It has been up since 2026-11-20 with Wi-Fi connected throughout, and NetBird shows it connected. One `inventory.py` scan missed it: the first step gives each address 1 s to answer on port 22, and a Mac mini on Wi-Fi can be slower than that (likely Wi-Fi power save).
- **Fix:** `inventory.py` now remembers where machines answered (`~/.ssh/known_hosts_ocs_macminis.last-ips`) and gives those addresses two slower 3 s tries when they miss the 1 s pass. Three scans in a row then found all 20 set-up machines, about 8 s each.
- **#11:** the stick run never brought up its network, and the team found the install broken, so #11 is being reinstalled from the autoinstall stick. It will be set up with a re-copied FIX stick (new key).
- **The original #11 is scrapped.** Reinstalling from the autoinstall stick failed with "failed to find matching device". The storage rule is `match: size: largest`, so the installer saw no usable disk. After a reboot it showed the Mac's folder-with-question-mark (nothing to boot). The disk is most likely dead or disconnected; it wasn't diagnosed further, as there are spare Mac minis.
- **Post-it 32 becomes #11** (team, 2026-11-30). In the local table, the old #11's row was retired, rewritten without a comma so that neither the scan nor the stick's `awk` lookup can match it, and #32's two serial readings now map to 11. Checked: a stick-style lookup of a #32 serial gives #11, and the old #11's serial gives nothing.
- **Sticks already copied still hold the old table**, so #32 will come up as `ocs-intelligence-macmini-32`. It then gets renamed to #11: `--tags hostname -e macmini_number=11`, its number file, and NetBird. The kit in `build/stick` now has the new table, for future copies.
- **#4 gave up after 5 tries; fixed and `DONE`.** By its own clock:
  - Try 1 (after the reboot) failed at `uv pip sync` from silver's wheelhouse. That was likely the window when #25 was switched off by accident (#25 back up at 10:59 by its clock).
  - Tries 2–3 failed the new "Wi-Fi reaches the router" check, and tries 4–5 failed before any task (`uv tool run` couldn't fetch ansible-core: "Request failed after 3 retries").
  - Cause: Wi-Fi was associated with an address, but the router never answered it (neighbour entry for `192.168.8.1` on `wlp2s0`: `FAILED`). Wi-Fi is the preferred route (metric 100), so every connection failed even though the cable link never dropped.
  - Fix: `systemctl restart netplan-wpa-wlp2s0` over the cable brought it back (router `REACHABLE`, PyPI 200). Then the tries counter was reset and the service restarted, and it reached `DONE` in about 1.5 min.
- **Pattern:** this is a third Wi-Fi failure mode for the `wl` driver, after the two stuck rejoins (#7, #18): associated but passing no traffic to the router. Each time, restarting `wpa_supplicant` fixed it. A watchdog that checks the router answers over Wi-Fi, not just that Wi-Fi is associated, would cover all three. Deferred by the team.
- **#1 (`RX055…`) was misread in the table** as `RX05S…`, so its stick printed "serial not found". It was renamed `ocs-intelligence-macmini-1` mid-run, before NetBird, and its real serial was added to the local table.

**2026-12-01: 27 Mac minis set up (#1–#25, #27, #28).**
- **#2, #3, #5 and #6** finished by the stick alone (#6 after its loose cable was reseated). **#4** finished after a Wi-Fi restart (above).
- **#32 → #11:** the Post-it 32 machine finished by the stick as `ocs-intelligence-macmini-32` (12-01, about 2 min after the reboot). It was then renamed `ocs-intelligence-macmini-11` with `--tags hostname -e macmini_number=11`, plus its number file and its NetBird peer (`100.75.94.246`, after checking no `-11` peer existed).
- **#1** failed again, the same way as #4: Wi-Fi associated but the router unreachable, and Wi-Fi was the preferred route. Its number file was also empty: the stick had been rerun on it, and the sticks' table still had the misread serial. Over its cable: number file set to 1, `netplan-wpa-wlp2s0` restarted (router reachable, PyPI 200), tries reset, service restarted. `DONE` 1.5 min later.
- **Fleet now:** 27 set up (#1–#25, #27, #28). Not set up: #0 (`mastermac`). Dead: #26 and the original #11. Out: #29–#31 (no power cables).
- **The `wl` Wi-Fi issue has hit four machines:** #7 and #18 (no rejoin), #4 and #1 (associated, router unreachable). Each was fixed by restarting `wpa_supplicant`. This is the case for the watchdog.
- **Post-it 31 becomes #26** (team, 2026-12-01), replacing the original #26 (doesn't boot since 2026-11-18). This mirrors 32 → 11:
  - In the local table, the dead #26's row was retired (no comma) and #31's serial mapped to 26. Checked: a stick-style lookup gives 26 for #31's serial, and nothing for the dead #26's.
  - The dead machine's NetBird peer was renamed `ocs-intelligence-macmini-26-dead` (offline since 2026-11-18, still `100.75.176.246`) rather than deleted, which frees the name.
  - The kit in `build/stick` has the new table. Sticks already copied still name it `-31`, so rename it afterwards if needed.
  - The router's #26 reservations (`.36`/`.76`) still point at the dead machine's MACs. They need updating before the next `reservations.py --apply`, and that changes existing router entries, so ask first.
- **Fleet target:** 28 nodes (#1–#28) plus the `mastermac` (#0). #29 and #30 are out of use.

**2026-12-01: DHCP reservations for the whole fleet; every Mac mini on its fixed address.**
- **Dry run:** `reservations.py` found 55 entries: wired and Wi-Fi for 27 machines, plus wired for the new #26 (Post-it 31, mid-setup, found by its serial). No clashes.
- **First `--apply` failed:** it took its backup, then `router command failed (255): client_loop: send disconnect: Broken pipe`. The ~13 KB uci script was sent as one SSH command line, which the router's SSH server drops. Checked afterwards: still the original 6 `ocs_mm` sections and 0 pending uci changes, so nothing was applied. (The 6-entry applies before were short enough.)
- **Fix:** `router()` now sends long scripts on stdin (`ssh … 'sh -s'`) with `set -e` before `uci commit`, so a failing `uci set` stops before anything is committed. Tested with a 16 KB read-only script first. Then `--apply`: backup `/root/dhcp.backup-2026-12-01-101928`, **55 of 55 entries verified**.
- **Router afterwards:** 58 host sections (56 `ocs_mm` plus the 2 rigs, `.112`/`.213`, untouched), pool unchanged (`.100`–`.249`), 0 pending changes, dnsmasq running, HTTPS out OK.
- **Moving the machines:** a small script ran `networkctl reconfigure` in the background only on interfaces whose address differed from the reservation. #2–#4 went first as a test, then the other 22 (#25 and #27 were already right; the new #26 was skipped). After 20 s, **all 27 answered SSH on their fixed address** (`.50+N` Wi-Fi; #25 on `.35` wired), and NetBird showed all 27 connected. No machine got its Wi-Fi stuck.
- **Still to do:** the new #26 had its number file set to 26 before its kernel reboot, so it should come up as `ocs-intelligence-macmini-26`. Its Wi-Fi entry still has the dead #26's MAC; rerun `--apply` once its Wi-Fi is up.

**2026-12-01: #26 done, all 28 set up; health check script; clocks fixed fleet-wide.**
- **#26 (Post-it 31) came up as `ocs-intelligence-macmini-26`.** Its number file was set before the kernel reboot. The scan at first refused it: its host key differed from the dead #26's pinned key, which is the expected case for a replacement. Only that name's line was removed from `~/.ssh/known_hosts_ocs_macminis`. Its Wi-Fi reservation was re-applied (backup `/root/dhcp.backup-2026-12-01-102748`, verified), and it moved to `.76`. A stray second `--apply` in the same command re-set identical values; the router checked fine afterwards (56 `ocs_mm` + 2 rig sections, 0 pending).
- **`infra/macmini/health.py`:** a read-only probe over SSH at each reservation (pinned keys), plus NetBird from the API. One line per machine, exit 1 on any problem, `--fix-wifi` restarts `wpa_supplicant` (the sudo path was tested with `true`). Documented in the setup guide under "Health check"; there's an offline test for its verdicts.
- **What its first run found:**
  - **Every clock unsynced, a real problem.** Ubuntu 26.04's chrony uses NTS; the NTS-KE sessions to `*.ntp.ubuntu.com:4460` time out on the school network. Its bootstrap sources are marked `require`, so chrony put working plain-NTP sources in state `W` and never synced. #1 was 41 s fast; freshly flashed machines were ~30 min apart.
  - **Plain NTP (123/udp) works** to pool.ntp.org, Google, Cloudflare, Ubuntu, Microsoft and NIST. The router's NTP is 133 days off.
  - **Fix**, in `base.yml` (tag `time`): empty `ubuntu-ntp-pools.sources` and add `ocs-ntp.sources`, then `chronyc reload sources`. #1 first (it stepped 41 s, synced to time4.google.com within 2 ms), then #2–#28: all `failed=0`, and all synced.
  - **False alarms, fixed in the script:** one `ping` from 28 machines at once loses replies, though alone each gets 3/3. The ping now starts at a random moment in the next 3 s, tries up to three rounds, and falls back to a TCP connect to the router's DNS port when that traffic leaves by Wi-Fi. Wi-Fi signal can't be read without root, so it was dropped. Four runs after the fixes: 27 of 28 OK each time.
  - **Still real:** #27 has a reboot pending from unattended upgrades.
- **2026-12-01:** the spares' Post-its were relabelled to match their hostnames (32 → 11, 31 → 26), so every Post-it now matches its machine's name.

**2026-12-01: the mastermac (#0) set up; upgrading itself to 26.04.**
- **What it is:** Ubuntu **24.04.5 desktop** (GNOME, NetworkManager), user `ocs` (already a sudoer, same password as the fleet), the `wl` driver loaded but Wi-Fi unconfigured. It had no SSH server; the team ran a one-line script served from silver (`/srv/ocs-cache/keys/mastermac-ssh.sh`) that installs `openssh-server` and the laptop's public key for `ocs`.
- **Playbook changes for a desktop:** `ocs_manage_network` (true by default; false for #0) swaps `network.yml` (netplan, networkd) for `network_desktop.yml` (a NetworkManager keyfile for `OCS_Intel`). `desktop.yml` stops GNOME blanking the screen; it was turning off after a few minutes (team). `ocs_apt_packages_skip` lets a host skip packages its release lacks.
- **Run 1** failed at the package install: `No package matching 'awscli'`. 24.04 dropped it (snap only); an earlier `apt-cache show` check had passed on #0's stale lists. **Run 2**, with awscli skipped: `failed=0`, renamed `ocs-intelligence-macmini-0`, NetBird `100.75.222.204`, Ray check 285.
- **Screen fix** applied and verified in the live session (`idle-delay` 0, not writable). **Reservations** for #0: `.10` wired, `.50` Wi-Fi (backup `/root/dhcp.backup-2026-12-01-112756`); all 58 entries (29 machines) verify. (A stray second `--apply` in the same command re-set identical values.)
- **Release upgrade to 26.04**, so it matches the fleet: `mastermac-release-upgrade.sh`, installed as `ocs-release-upgrade.service`, so it runs on #0 without the laptop. It waits for apt, finishes 24.04 updates, reboots if asked (at most 3 reboots in all), then runs `do-release-upgrade -f DistUpgradeViewNonInteractive`, reboots into 26.04, and disables itself (`DONE` in `/var/log/ocs-release-upgrade.log`). Started 11:28; 24.04 needed no reboot, so it went straight to the upgrade.
- **Afterwards:** rerun the playbook on #0 from the laptop, and remove its awscli skip. #0 moves to `.10`/`.50` on the upgrade's reboot.
- **No leftovers (team's ask):** on `DONE` the upgrade service now removes its unit, script and state dir and reloads systemd, leaving only its log, which gets read and then deleted at the next playbook run on #0. A `STOPPED` run keeps everything. The new script was swapped in on #0 with a rename (`install` to `.new`, then `mv`) while the upgrade ran, so the running shell kept reading the old file; the reboot picks up the new one. Removed: the one-time SSH script from silver's cache, and the copies in #0's `/tmp`.

**2026-12-02: #0 on 26.04 and set up; fleet health; Wi-Fi vs wired throughput.**
- **#0's unattended upgrade worked.** `ocs-release-upgrade` reached `DONE` on Ubuntu 26.04.1 (kernel 7.0.0-44, as on the fleet) and removed its unit, script and state; its log stays, as the team asked. #0 came back on its reservations (`.10` wired, `.50` Wi-Fi), with NetworkManager Wi-Fi and NetBird connected.
- **One upgrade leftover on #0:** `logrotate.service` failed because `/etc/logrotate.d/cloud-init` (24.04) and `cloud-init-base` (26.04's split package) both rotate `/var/log/cloud-init*.log`. A fresh 26.04 machine (#7) has only `cloud-init-base`, so the old file was removed; logrotate then succeeded, with 0 failed units. `ocs_apt_packages_skip: [awscli]` was dropped from #0's host_vars, and a full playbook run on 26.04 finished `failed=0` with the Ray check passing (285).
- **Health check, #1–#28:** 26 of 28 OK.
  - #27's pending reboot was done (back in 91 s, OK).
  - **#6:** unreachable; NetBird lost it at 00:49. Its Wi-Fi had dropped and rejoined at 00:27, then passed no traffic: "associated, router unreachable", the same as #4 and #1. With its cable in, `health.py 6 --fix-wifi` reported `fixed`, and it's OK on `.56`.
  - #6's screen showed its old serial-based name because of a tty1 login from 2026-11-30 11:45, just before setup renamed it; its real hostname was right throughout.
  - **Five machines** have now had `wl` Wi-Fi stuck states: #7, #18, #4, #1, #6.
- **Throughput** (a Python TCP sender/receiver over SSH, 8 s each, nothing installed):

  | Path | Mb/s |
  |---|---|
  | Wired #25 → #0, through the router's switch | **940** |
  | Wi-Fi #2 → #1, alone | 29 |
  | Wi-Fi #12 → #11, alone | 42 |
  | Wi-Fi, 4 pairs at once (#4→#3, #6→#5, #8→#7, #10→#9) | 4, 18, 9, 5: **~36 in total** |

  Mac-to-Mac on Wi-Fi crosses the one 5 GHz channel twice (to the router, then back), and every Mac mini shares that airtime. For a Ray cluster moving data between 29 nodes, Wi-Fi gives roughly 1 Mb/s per node under load against ~940 Mb/s wired. Wiring every node also takes the stuck-Wi-Fi problem out of the data path.
- **Wi-Fi watchdog on all 29** (team, 2026-12-02: "add a watchdog and whatever you want to make sure the Wi-Fi is regularly up"):
  - `iw dev wlp2s0 get power_save` is already `off` on the `wl` driver, so power saving isn't the cause.
  - `ocs-wifi-watchdog.timer` runs every 2 min (randomized by 60 s across the fleet). It checks the router answers pings over Wi-Fi, and restarts Wi-Fi on the 2nd failed check in a row, then every 5th while it stays broken. It never reboots.
  - **Tested with forced failures**, with a cable in as a safety net: on #6 (networkd: `netplan-wpa-wlp2s0` restarted, reconnected in seconds, the next real check logged "OK again") and on #0 (NetworkManager: `nmcli device disconnect/connect`, back on `.50`).
  - Rolled out to the other 27: all `failed=0`. `health.py` now checks the timer and shows Wi-Fi restarts in the last 24 h (`wifi-fix N`, flagged above 3).
  - **Result:** `health.py` reported **29 of 29 OK**, the first fully clean run.

**2026-12-03: wiring decision for the Mac mini cluster (decision 0016, proposed).**
- **Options weighed with the team:** one big switch, or smaller switches below a central one (24-port plus the 8-port on hand, or 16-port plus 8-ports).
- **What matters:** per-port speed is the same (1 Gb/s, non-blocking) on all of them. What differs is the 1 Gb/s link a group of switches shares to the rest. For inference that's irrelevant: requests are KB, and model copies are capped by silver's own 1 Gb/s port. For training (data-parallel gradient exchange every step), it slows every step.
- **The team expects both inference and training**, so: **one 48-port unmanaged gigabit switch**, every Mac mini on it (#0 and #25 included), plus one cable to the router. The router stays out of Mac-to-Mac traffic.
- **Afterwards:** wired becomes the main link (metrics swapped fleet-wide), Wi-Fi the watchdog-protected backup, and Ray uses `.10+N`.
- **Shopping:** to be shortlisted on Amazon through a Windows Claude Code session with `--chrome`, since Claude in Chrome isn't supported from WSL. The C: guard hook got a one-folder exception for `Downloads\claude-satellite` (user-approved, 2026-12-02). The satellite runs, but the Chrome extension wasn't connected yet.

**2026-12-03: fire safety for the rigs and the Mac mini corner (team discussion).**
- **Rig power, as the team describes it:** the GPU rigs' risers are fed from the power supplies' SATA cables through SATA-to-Molex adapters. Overcurrent protection on the PSUs is unknown, and the rigs plug straight into the wall. Forum reports name SATA-to-Molex riser power as the most common cause of rig fires; the fix is Molex or PCIe cables straight from the PSU. Not done; flagged once.
- **Kit discussed (not yet bought):**
  - Phone-alerting smoke alarms over the rigs and the Mac minis.
  - A CO₂ (or clean-agent) extinguisher next to the equipment. Dry powder ruins electronics, so it's only a backup.
  - A wall-mounted fire blanket (kept on the wall, not under equipment).
  - Cement backer board (HardieBacker/Durock, ASTM E136 non-combustible) as the surface under everything. Not bare metal, which can short open rig boards.
  - Optional: heat-triggered suppression units.
- **Idea to build later: temperature alerts.** `health.py` already reads each Mac mini's CPU package temperature. Add the rigs' GPU temperatures (`nvidia-smi`), and alert (for example a NetBird-reachable notification, or a scheduled run that exits 1) when anything runs unusually hot.
- **Purchase picks for decision 0016** (team, 2026-12-03):
  - **Switch: NETGEAR GS348**, $249.99 new, 4.8★ from ~54.7k ratings, fanless. The managed GS348T had only used offers.
  - **Cables: 30 Cable Matters Cat6** at about $2 each. The 5 ft five-colour 5-pack ($9.99) slightly undercut the team's 4 ft 10-pack deal ($21).
  - **Research:**
    - Shortlists came from a Windows Claude Code satellite with `--chrome`, browse-only: 4 runs, about $6.30 of usage.
    - The cheapest qualifying options (Tenda TEG1050F, Cusnetx cables) were checked by web search. The Tenda is a real, current model with no long-term data; there was nothing at all on Cusnetx. The team chose established brands.
  - **Fire safety:** the team chose cement board under the equipment, plus extinguisher and smoke alarms; no fire blanket. Purchases are the team's.
- **Ordered** (team, 2026-12-03):
  - NETGEAR GS348 ([B071KWTT8N](https://www.amazon.com/dp/B071KWTT8N)), after weighing a 24-port plus the 8-port: same speed for inference, ring training and two separate clusters, but it holds exactly 29 with no spare ports. The 48 holds the whole fleet plus class use.
  - 3 packs of Ethernet cables ([B0F2RZF2Y5](https://www.amazon.com/dp/B0F2RZF2Y5)).
  - 4 white Mac mini power cables ([B0GXKCKJDR](https://www.amazon.com/dp/B0GXKCKJDR)), for #29 and #30 plus two spares.
- **Cable count to check on arrival:** 31 Mac minis plus 1 uplink to the router means 32 Ethernet cables. Three 10-packs would be 2 short.
- **When it arrives:**
  - Set up #29 and #30 with the FIX stick (new key: check it's still valid); reservations `.39`/`.79` and `.40`/`.80`.
  - Cable everything into the GS348, with one cable to the router.
  - Swap route metrics fleet-wide to wired first, and point Ray at `.10+N`.
  - Re-measure throughput, run `health.py`, and bring up one Ray cluster with #0 as head.
