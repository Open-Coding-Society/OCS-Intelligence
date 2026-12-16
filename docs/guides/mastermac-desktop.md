---
status: draft
last_verified: 2026-12-07
---

# How to use the mastermac's desktop (the cluster head)

By the end you can read the cluster at a glance on the room monitor, open the cockpit and a terminal from the keyboard, and change the desktop's look through the repo.

**Draft:** deployed to #0 on 2026-12-07 with the playbook (`failed=0`, and a rerun changed nothing). The live wallpaper, its timer, and the look settings were checked on the machine. The four new shell extensions only load after the next login, so the blurred panel, Vitals and Space Bar haven't been seen running yet. Nobody has looked at the screen since the change.

## Before you start

- You're at #0 (the Mac mini with the monitor and keyboard), signed in as `ocs`. To change it from a laptop, see [set up the Mac minis](../operations/set-up-mac-minis.md#the-mastermac-0).
- Everything below is set by [`tasks/desktop_look.yml`](../../infra/macmini/ansible/tasks/desktop_look.yml), from files in [`files/desktop/`](../../infra/macmini/ansible/files/desktop/). Change those, not the machine. A rerun puts managed settings back.

## What's on the screen

**The wallpaper is the cluster dashboard** (since 2026-12-16), on the desktop and on the lock screen.
- **What draws it:** every 30 s, `ocs-wallpaper` renders the dashboard's wallpaper view (`http://127.0.0.1:8099/?wallpaper`) with headless Firefox into `~/.local/share/ocs/cluster-wallpaper.png`, and GNOME repaints.
- **Layout:** the rack wall is on the left and the last-hour charts on the right. The middle column is left clear where GNOME's lock-screen clock goes.
- **Lock screen:** GNOME blurs its background, so blur-my-shell takes over the lock screen with an effects-free pipeline, `pipeline_ocs_clear` in `look.dconf`, and the dashboard shows sharp.
- **Fallback:** if the dashboard or Firefox fails, `ocs-wallpaper` draws the earlier ring map into the same file instead (`ocs-wallpaper --map` forces it):

| Looks like | Means |
|---|---|
| Lavender dot | The node answers pings at its reservation (Wi-Fi `.50+N` or wired `.10+N`) |
| Small dark centre in the dot | It answers on the cable |
| Green, glowing dot and spoke | It has joined the Ray cluster (from the Ray dashboard on #0) |
| Red ring | No answer on either link for two probes in a row (about 2 minutes) |

- **Notifications:** when a node drops or comes back, a desktop notification names it, whichever picture is showing.

**The cluster dashboard, full page:** "Cluster dashboard" in the dock (or `ocs-dashboard-kiosk`) opens it full-screen in Firefox, live every 5 s, with hover details; Alt+F4 closes it. It opened at login for a few hours on 2026-12-16, until it became the wallpaper.
- **The rack wall:** every Mac mini drawn where it sits, six to a rack, with #0 as the head.
  - **Tint:** CPU temperature, on the 35–100 °C scale shown beside it.
  - **Text:** temperature, % busy and the live clock speed.
  - **Bar:** load.
  - **Green ring:** joined Ray.
  - **Red outline and "▲ Throttling at … GHz":** 95 °C or more.
  - **Dashed outline and "Not answering":** down.
- **The header** says in one sentence how many are answering, how many are in Ray and how many CPUs are in use, and names anything down or throttling.
- **The right column:** Ray's CPUs in use, tasks running and waiting, actors, object store, network in and the hottest CPU. Below that, two charts for the last hour (fleet CPU busy; hottest and average CPU temperature), and a strip of every node's temperature for the last hour, rack by rack, which shows when and where throttling happened.
- **Data:** `ocs-dashboard` reads Prometheus on #0 every 5 s (`http://127.0.0.1:8099`, localhost only). Hover a tile for memory, fan speed and network.
- **Rack order is assumed:** #1–#6 in rack 1, and so on. If the racks are arranged differently, change `ocs_dashboard_racks` in [#0's host_vars](../../infra/macmini/ansible/host_vars/ocs-intelligence-macmini-0.yml) and rerun `--tags dashboard`.

**The cockpit** is a maximized Ghostty window running tmux session `cockpit`. It opened at login until 2026-12-16, when the dashboard took over.
- Window 1 (`cluster`): `ocs-fleet` (every node's wired and Wi-Fi ping, and Ray membership, refreshed every 5 s) beside `btop`.
- Window 2 (`shell`): a shell.

Closing the window leaves the session running. Reopen it with **Super+Shift+Enter** or the dock.

**Top bar:** Vitals shows CPU, memory, the hottest temperature and network. Click it for every sensor. GNOME's own dots in the top bar show the workspaces.

**Screen lock** (team decision, 2026-12-08):
- One root service, `ocs-screen-lock`, does all of the locking (`journalctl -u ocs-screen-lock` shows what it watches and when it locks).
- After 10 minutes with no keyboard or mouse input, the screen locks. The service reads the keyboard and mouse itself. GNOME's own idle counter missed real input on #0, and the first version, which trusted it, locked every 30 s while people typed (fixed 2026-12-14).
- The lock screen shows the wallpaper (the cluster dashboard) sharp, with GNOME's clock in the clear middle column. Until 2026-12-16 it was actually blurred: GNOME blurs the lock-screen background itself, which blur-my-shell's `blur=false` didn't stop. GNOME would turn the monitor off when locked, so the service nudges a virtual mouse 1 px every 20 s while locked. Its nudges don't count as input.
- GNOME's own idle lock isn't used because its timer also blanks the screen.
- GDM signs `ocs` in automatically, so after a reboot or power cut the map, cockpit and timers come back with nobody there. The session locks itself about 8 s after an automatic login.
- To unlock, type `ocs`'s password. From a laptop: `loginctl unlock-session <id>` over SSH.

## Keys

| Keys | Does |
|---|---|
| Super+L | Lock the screen now |
| Super+Enter | New Ghostty terminal |
| Super+Shift+Enter | The cockpit |
| Super+1…4 | Go to workspace 1–4 |
| Super+Shift+1…4 | Move the window to workspace 1–4 |
| Super | Overview and search |
| tmux: Ctrl+b then `\|` or `-` | Split the pane side by side or stacked |
| tmux: Ctrl+b then 1 / 2 | Cockpit window 1 or 2 |
| In `ocs-fleet`: `r` / `q` | Probe now / quit |

## Commands

| Command | Does |
|---|---|
| `ocs-dashboard-kiosk` | Open the cluster dashboard full-screen (`systemctl status ocs-dashboard` for its service) |
| `ocs-fleet` | Live fleet table. `--once` prints it once; `--json` prints one probe as JSON |
| `ocs-cockpit` (or `cockpit`) | Attach to the cockpit session (creates it if needed) |
| `ocs-wallpaper --force` | Probe and redraw the wallpaper now |
| `systemctl status ocs-screen-lock` | The screen lock service. Its idle limit is `OCS_IDLE_LOCK_SECONDS` in its unit (600) |
| `cd ~/OCS-Intelligence/infra/macmini/ansible && uv run --group ansible ansible macminis -m ansible.builtin.command -a "uptime -p"` | Run a command on every Mac mini (#0 is a control node) |
| `fastfetch` | This machine at a glance (shown when a Ghostty window opens) |
| `ll`, `la`, `tree` | `eza` listings with git status |
| `z <part of a path>` | Jump to a folder you've been to (zoxide) |
| Ctrl+R, Ctrl+T | Fuzzy history search, fuzzy file picker (fzf) |

**Grafana** in the dock opens *OCS Fleet*: every Mac mini's up/down state, CPU, memory, CPU temperature, network, disk and swap, from Prometheus on #0. It also has *Node Exporter Full* for one machine at a time, and Ray's own dashboards. Viewing needs no login. Editing needs `admin` (password in the laptop `.env`, `MASTERMAC_GRAFANA_ADMIN_PASSWORD`). How it's set up: [set up the Mac minis](../operations/set-up-mac-minis.md#the-mastermac-0).

The **Ray Dashboard** in the dock opens `http://127.0.0.1:8265`. It answers only while a Ray head runs on #0. Ray 2.60 has token auth on: the browser asks for the token, which is in `~/.ray/auth_token` (`ocs-fleet` reads it from there by itself). Checked on 2026-12-07 with a throwaway head: `ocs-fleet` showed `ray 1 nodes` and #0 in Ray.

## The look, and where it lives

| Part | Choice | File in `files/desktop/` |
|---|---|---|
| Palette | [Catppuccin](https://github.com/catppuccin/catppuccin) Mocha, peach (OCS orange) as the accent | everywhere |
| GNOME | Yaru dark, orange accent, Inter / JetBrains Mono, Bibata cursor, 4 fixed workspaces | `look.dconf` |
| Shell extensions | Blur my Shell (static blur, panel and dock only), Just Perfection, Vitals; desktop icons off | zips kept in [`files/desktop/extensions/`](../../infra/macmini/ansible/files/desktop/extensions/README.md), listed in [#0's host_vars](../../infra/macmini/ansible/host_vars/ocs-intelligence-macmini-0.yml) |
| Terminal | [Ghostty](https://github.com/ghostty-org/ghostty) (default terminal) | `ghostty.conf` |
| Prompt | [starship](https://github.com/starship/starship) | `starship.toml` |
| System info | [fastfetch](https://github.com/fastfetch-cli/fastfetch), OCS logo, no serial | `fastfetch.jsonc`, `fastfetch-logo.txt` |
| Monitor | [btop](https://github.com/aristocratos/btop) with [catppuccin/btop](https://github.com/catppuccin/btop) | `btop-catppuccin_mocha.theme` |
| Shell tools | eza, bat (`bat`), zoxide, fzf | `bashrc` |
| Wallpaper | `ocs-wallpaper` (live), the static version in `ocs-cluster-wallpaper.svg` | `ocs-wallpaper`, `ocs-wallpaper.{service,timer}` |

Why this set:
- **GNOME stays.** The team uses this screen and its Wi-Fi menu, and the screen-never-blanks settings are GNOME's.
- **Libadwaita apps aren't re-themed.** GTK theme hacks break them, so the native dark style and accent are used.
- **Blur is static** and covers only the panel and dock. The Haswell iGPU then does almost nothing, so the Ray head doesn't compete with the desktop.

To change something, edit the file, then run from the laptop:

```bash
cd infra/macmini/ansible
uv run --group ansible ansible-playbook site.yml --limit ocs-intelligence-macmini-0 --tags desktop
```

`look.dconf` isn't locked: tweak in Settings freely, but the next run with `--tags desktop` resets those keys. After changing `ocs-wallpaper`'s drawing code, refresh the static copy with `python3 infra/macmini/ansible/files/desktop/ocs-wallpaper --static infra/macmini/ansible/files/desktop/ocs-cluster-wallpaper.svg`; a test checks they match.

## Check it worked

- `systemctl --user list-timers ocs-wallpaper.timer` shows it ran within the last minute.
- `grep -o 'cluster head · [^<]*' ~/.local/share/ocs/cluster-wallpaper.svg` shows the current count.
- `gnome-extensions list --enabled` includes `blur-my-shell@aunetx`, `just-perfection-desktop@just-perfection`, and `Vitals@CoreCoding.com` (after a login).

## If something goes wrong

| Symptom | Likely cause | Fix |
|---|---|---|
| No blur, no Vitals, no workspace bar | Extensions installed while logged in; Wayland loads them at login | Log out and back in |
| An extension shows an error after a GNOME update | The pinned version doesn't support the new GNOME | Pick a new `version_tag` (link in host_vars) and rerun |
| Wallpaper still the old picture | Timer not running (user session not started) | `systemctl --user start ocs-wallpaper.timer`; `journalctl --user -u ocs-wallpaper` |
| Every node red | #0's network is down, or the LAN changed | `ocs-fleet --once`; check `OCS_LAN_PREFIX` |
| Ghostty doesn't open | GPU/OpenGL problem | Use the GNOME Terminal from the app grid; `ghostty` from it shows the error |
