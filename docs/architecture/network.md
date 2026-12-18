---
status: current
last_verified: 2026-09-18
---

# Network

How traffic gets from the internet to a GPU in a school building whose network blocks the usual ways of doing that. Addresses and ports: [hosts](../reference/hosts.md).

## The path

```text
Internet ──HTTPS──▶ EC2 Nginx (TLS, ai.opencodingsociety.com)
                     ├─ /v1/*           ──▶ LiteLLM :4000 ──▶ 127.0.0.1:9100 admission gateway ──NetBird──▶ rig :9000 orchestrator
                     │                                                              └──NetBird──▶ Mac mini #0 :9000 front door ──LAN──▶ #1-#30 :8080
                     ├─ /cluster/       ──NetBird──▶ Mac mini #0 :8099 cluster dashboard (OCS sign-in, cached 5 s)
                     └─ /               ──▶ 127.0.0.1:3000 Open WebUI on EC2 (OCS sign-in)
```

Operators and teammates off the school network reach the OCS LAN itself over NetBird: [the LAN from anywhere](#the-ocs-lan-from-anywhere).

- **EC2 is the only public host.** It has the public IP, the DNS name, and the Let's Encrypt certificate (Certbot). Port 80 redirects to 443.
- **The rig has no inbound exposure to the internet.** EC2 reaches it over the NetBird overlay using its `100.75.x.x` address.
- **Nginx settings for `/v1/`** ([`infra/ec2/llm-relay-nginx.conf`](../../infra/ec2/llm-relay-nginx.conf)): `proxy_buffering off` and `proxy_request_buffering off` so tokens stream immediately; `proxy_read_timeout` and `proxy_send_timeout` of 3600 s so long waits in line aren't cut off; `client_max_body_size 2m`. The path isn't rewritten, so `/v1/models` stays `/v1/models`.
- `/` (Open WebUI) runs on EC2 itself since 2026-12-07 ([0018](../decisions/0018-ocs-linked-litellm-keys.md)), behind the OCS sign-in check, with a 300 s read timeout and WebSocket upgrade. Open WebUI's OCS model calls use the public `/v1` API through LiteLLM.
- `/cluster/` is Mac mini #0's dashboard ([`tasks/dashboard.yml`](../../infra/macmini/ansible/tasks/dashboard.yml)), behind the same sign-in. Only GET; request headers (the OCS cookie) aren't passed on; answers are cached 5 s ([`nginx-ocs-cluster-cache.conf`](../../infra/ec2/nginx-ocs-cluster-cache.conf)), so any number of viewers cost #0 one request per 5 s.

## The OCS LAN

As of 2026-10-23. Sources: the [rig routing playbook](../../evidence/sprint4/2026-10-22-rig-routing.md) (done 2026-10-22), the team's report of the router setup on 2026-10-23, and measurements on 2026-10-22/23 ([link speed](../../evidence/captures/2026-10-22-rig1-gigabit-link.md), [rig to rig](../../evidence/captures/2026-10-22-rig-to-rig-iperf3.md), [internet](../../evidence/captures/2026-10-23-rig-internet-throughput.md)).

The room's wall jacks don't work, so the rigs sit on a private LAN behind the school Wi-Fi:

```text
School Wi-Fi (PUSD-Onboard, district filter)
   │  Wi-Fi: Mac mini's built-in BCM4360, open side of the SSID
Mac mini (Ubuntu): NAT + DHCP, 10.42.0.1/24 on its Ethernet
   │  Ethernet into the router's WAN port
GL.iNet Flint 2 (GL-MT6000): OCS LAN 192.168.8.0/24, admin 192.168.8.1
   ├─ LAN port 2:    Rig 2 (wired)
   ├─ LAN port 3:    Rig 1 (wired)
   ├─ LAN port 4:    orchestrator testing
   ├─ LAN port 5, 6: other groups in the class
   └─ Wi-Fi OCS_Intel: 5 GHz only (2.4 GHz off)
```

- **Ports and Wi-Fi** are as the team reported on 2026-10-23. Rig 2 has been wired since at least 2026-10-20.
- **Speeds:** each rig links at 1 Gb/s, rig to rig carries 934 Mb/s each way, and the router answers in ~0.5 ms. The internet is the bottleneck: ~60–90 Mb/s each way, **shared** by everything on the LAN (~84 Mb/s with both rigs at once). Every byte to the internet crosses the Mac mini's single Wi-Fi link. The hops behind the Flint weren't measured separately.
- **The LAN is shared with other groups.** Their devices are on the same `192.168.8.0/24` as the rigs. The orchestrators bind `0.0.0.0:9000` with no host firewall, so those devices can likely reach them (inferred, not tested). The observed Rig 1 configuration accepted the shared student key. The [key service cutover](../operations/deploy-ec2.md) replaces that entry with a private integration credential ([hosts](../reference/hosts.md#ports), audit S2 in the [Sprint 5 plan](../project/roadmap.md#sprint-5-plan)).
- **Planned, not built:** a WireGuard tunnel from the Flint to the EC2 relay ([pending playbook](../../evidence/pending-playbook.md), Sprint 5).
### DHCP on the Flint

Read from the router over SSH on 2026-11-13 (firmware 4.9.0), nothing changed:

| Setting | Value |
|---|---|
| LAN | `192.168.8.1/24` (netmask `255.255.255.0`) |
| DHCP pool | `.100`–`.249` (`start 100`, `limit 150`), 12 h leases |
| Reserved | Rig 1 `.112`, Rig 2 `.213` (by MAC; who set them isn't recorded) |
| Free, outside the pool | `.2`–`.99` |

- **Access:** web UI `http://192.168.8.1`, or `ssh root@192.168.8.1`. Both take `FLINT_ADMIN_PASSWORD` ([configuration](../reference/configuration.md)). It's OpenWrt underneath: DHCP is `uci show dhcp`, current leases are `/tmp/dhcp.leases`.
- **Changing it:** back up first (`uci export dhcp > /root/dhcp.backup-<date>`), only add entries, and reload with `/etc/init.d/dnsmasq reload`, which keeps current leases. This router carries the rigs and other groups' devices.
- **Mac mini reservations:** Mac mini N gets `.10+N` wired and `.50+N` Wi-Fi, for N up to 39 (`.10`–`.49` and `.50`–`.89`). That's outside the pool, so the router never hands these addresses to anything else. [`reservations.py`](../../infra/macmini/ansible/reservations.py) generates the entries from the LAN scan (MACs) and the Post-it numbers, not by hand:
  - With no flag, it shows them and checks for clashes with existing reservations (read-only).
  - `--apply` backs up, adds only its own sections (`ocs_mmN_wired`, `ocs_mmN_wifi`), verifies, and prints the undo command.
  - Each `--apply` takes a timestamped backup on the router (`/root/dhcp.backup-<date>`) and prints the undo command.
  - A Mac mini doesn't move by itself until a reboot: `networkctl renew` gets a NAK and networkd keeps the old address. Use `sudo networkctl reconfigure <iface>` (it drops the address for a few seconds).
  - Status (2026-12-01): applied for all 27 set-up Mac minis (#1–#25, #27, #28), and every one answers on its `.50+N` Wi-Fi address (#25 on wired `.35`, wired first). #26's wired entry points at its replacement (Post-it 31); its Wi-Fi entry still has the dead machine's MAC until the replacement is scanned with Wi-Fi up and `--apply` is rerun.
  - The entries go to the router on stdin (`sh -s`, with `set -e` before the commit). The router's SSH server drops a long command line: the first fleet-wide apply, ~13 KB, broke the pipe and changed nothing (2026-12-01).
- **Router clock:** it read July 3 on 2026-11-13, so it isn't keeping time (not investigated). Widening the LAN to a /23 or /22 would give more room, but it isn't needed (31 × 2 = 62 addresses) and would change every device on the LAN.

- **Single points of failure** ([routing playbook](../../evidence/sprint4/2026-10-22-rig-routing.md#open-items)): the Mac mini, the pinned school access point, its out-of-tree `wl` Wi-Fi driver, and EC2.

## NetBird

A WireGuard-based overlay network. Both hosts are peers, and so are operator machines (the NetBird client, natively or in the [`infra/netbird/`](../../infra/netbird/) container). On 2026-09-16 the EC2 peer connected peer-to-peer and the rig peer connected **through a relay** ([discovery record](../archive/phase1-discovery.md)).

NetBird SSH needs a browser SSO approval for **every new connection**. For how operators work around that, see [NetBird access](../guides/netbird-access.md).

### Access policies

NetBird's built-in `Default` policy (every peer reaches every peer, both ways) is disabled. Access is one-way, group to group ([decision 0008](../decisions/0008-one-way-netbird-policies.md)):

| Group | Members | Can reach | Can be reached by |
|---|---|---|---|
| `ocs-gateway` | EC2 | `ocs-rigs` on TCP 9000, 3000 | `outbound-only`; anyone via NetBird SSH |
| `ocs-rigs` | Rig 1, Rig 2 | each other, all ports | each other; `ocs-gateway` (9000, 3000); `outbound-only`; anyone via NetBird SSH |
| `ocs-macminis` | the Mac minis (joined with a setup key that adds them to this group) | nothing | `outbound-only`, all ports |
| `ocs-head` | Mac mini #0 only (also in `ocs-macminis`) | nothing | `ocs-gateway` on TCP 8099 (dashboard) and 9000 (Mac mini LLM front door), plus everything `ocs-macminis` gets |
| `outbound-only` | operator machines | `ocs-gateway`, `ocs-rigs`, `ocs-macminis`, the whole OCS LAN (`ocs-lan`), all ports | **nobody** |
| `ocs-team` | teammates' laptops (added in the dashboard) | `ocs-macminis` and the LAN's `.0`-`.95` (`ocs-lan-team`), all ports; **not** EC2, the rigs or the DHCP pool | **nobody** |
| `ocs-lan` | no peers: the network resource `192.168.8.0/24` | — | `outbound-only` (routed through #0) |
| `ocs-lan-team` | no peers: resources `192.168.8.0/26` and `192.168.8.64/27` (`.0`-`.95`: the router and every Mac mini reservation) | — | `ocs-team` (routed through #0) |

"Anyone via NetBird SSH" is the `SSH Access` policies that NetBird's SSH feature created (source `All`, one per server). Policies are stateful: replies to a connection come back even though the rule is one-way. The rigs talk to each other both ways (`rigs-to-rigs`) so that Open WebUI on one rig can call a model served by the other. **This is temporary:** once a router (the planned Mac Mini, or EC2) sits between the rigs, traffic goes through it and `rigs-to-rigs` is removed.

The groups, policies and the `ocs-lan` network are recorded in [`infra/netbird/acl.json`](../../infra/netbird/acl.json). `python3 infra/netbird/apply.py check` compares that file with the live account; `apply` creates anything missing. Group membership is managed in the dashboard, not by the script. Last applied and checked: 2026-12-17 (`ocs-head`, `ocs-team`, `ocs-lan` and their policies; [pending playbook](../../evidence/pending-playbook.md)); before that [2026-10-15](../../evidence/captures/2026-10-15-netbird-access-policies.md).

### The OCS LAN from anywhere

Since 2026-12-17 the OCS LAN (`192.168.8.0/24`) is a NetBird *Network* (`ocs-lan`) with Mac mini #0 as its routing peer (masquerade on). Operators (`outbound-only`) get the whole `/24` through `wt0`: from home, the router's admin page (`http://192.168.8.1`), every Mac mini's LAN address and the rigs' LAN addresses work as if on `OCS_Intel`. Teammates (`ocs-team`) get only `.0`-`.95` (`192.168.8.0/26` + `.64/27`): the router and every Mac mini reservation, not the rigs (`.112`, `.213`) or the DHCP pool (`.100`-`.249`) where other class groups' devices sit (policy `team-to-lan`, narrowed the same day before anyone was invited). Checked from an operator laptop off the LAN: router ping ~10 ms, admin page 200, `ssh ocs@192.168.8.13`.

- **Who can't:** EC2, the rigs and the Mac minis aren't sources of `people-to-lan`, so they never get the route (they're on that LAN already).
- **What it exposes:** to operators, everything on the LAN, including other class groups' devices; to both groups, the Flint's admin page, which still needs its password ([DHCP on the Flint](#dhcp-on-the-flint)).
- **Routed traffic arrives as `192.168.8.10`** (#0, masquerade). That's inside `ocs-llama-firewall`'s trusted `.10`-`.40`, so llama-server and the unauthenticated `ggml-rpc-server` ports are open to whoever has the route. That's no wider than before: both groups already reach every Mac mini on any port over NetBird (`operators-to-macminis`, `team-to-macminis`).
- **If #0 is down,** the route is down. A second routing peer (any always-on Mac mini) can be added to `networks[0].routers` in `acl.json`.
- **On `OCS_Intel` itself** the laptop has the same `/24` locally and through NetBird. If LAN traffic misbehaves there, `netbird networks deselect ocs-lan-subnet` (and `select` again at home). Not tested yet.
- **Home networks on `192.168.8.0/24`** (GL.iNet's default) clash with it the same way: deselect it there.

## The district network

The school network doesn't block "servers" in general. It fingerprints known tunneling products. What we tried ([deck](../sources/2026-09-28-week0-1-mentor-deck.md) slides 10–11):

| Tool | Result | Root cause |
|---|---|---|
| Cloudflare Tunnel | Abandoned | Outbound port 7844 blocked network-wide (TCP and UDP) |
| ngrok | Abandoned | Three stacked failures: DNS sinkhole of tunnel hostnames, a CRL check blocked on port 80, then Ollama's DNS-rebinding protection returned 403 on the Host header |
| NetBird + AWS relay | **Works** | Already crossing this network for SSH, and not flagged as a tunnel |

Decision: [0004](../decisions/0004-netbird-over-cloudflare-ngrok.md). The lesson from the method: find the layer that owns the failure (port, DNS, or application) before changing tools.

Other side effects of the network, from 2026-09, before the rigs moved to the OCS LAN: the rig couldn't reach PyPI (DNS timeouts), and large downloads were slow (CUDA's 4.5 GB took ~80 minutes). Not re-checked since the move.
