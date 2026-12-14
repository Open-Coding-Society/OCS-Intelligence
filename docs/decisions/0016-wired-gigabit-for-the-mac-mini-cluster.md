---
status: proposed
date: 2026-12-03
deciders:
supersedes:
superseded_by:
---

# 0016. The Mac mini cluster runs over one 48-port gigabit switch, with Wi-Fi as the backup

## Context

[0013](./0013-ansible-baseline-with-ray-for-mac-minis.md) made Wi-Fi each Mac mini's main link, with wired as the backup, because the Mac minis had no switch ports. With 29 set up (#0–#28), Wi-Fi turned out too slow for cluster traffic. Measurements on 2026-12-02 ([log](../../evidence/pending-playbook.md)) used a Python TCP sender/receiver, 8 s per run:

| Path | Throughput |
|---|---|
| Wired, #25 → #0 (through the router's switch) | 940 Mb/s |
| Wi-Fi, one pair alone | 29 and 42 Mb/s |
| Wi-Fi, four pairs at once | 4, 5, 9 and 18 Mb/s: about 36 Mb/s shared |

- **Why Wi-Fi is so slow:** all the Mac minis share one 5 GHz channel, and a Mac-to-Mac transfer crosses it twice (in to the router, back out).
- **Wi-Fi is also unreliable here:** the `wl` driver got stuck on five machines (#7, #18, #4, #1, #6), each fixed by restarting Wi-Fi, now done by a watchdog.
- **What the cluster will run:** inference and training (team, 2026-12-02).
  - **Inference:** one model copy per machine is light on the network, apart from copying the models out (~145 GB for a 5 GB model on 29 machines: about 9 h on the shared Wi-Fi, about 20 min wired).
  - **Training:** data-parallel training exchanges gradients between all machines every step, all at once.

## Options considered

1. **Stay on Wi-Fi:** no cost, but about 1 Mb/s per machine under load, and the stuck-driver states.
2. **A 24-port switch plus 8-port switches below it:** cheaper, and the same 1 Gb/s per port. But each group behind an 8-port shares a single 1 Gb/s link to the rest. That doesn't matter for inference, but it slows every training step for the whole cluster.
3. **One 48-port unmanaged gigabit switch, uplinked once to the router:** every Mac mini has its full 1 Gb/s to every other at the same time.

## Decision

We chose **option 3**, because training needs all-to-all bandwidth, which only a single switch gives every machine.
- **Layout:** every Mac mini, #0 (the Ray head) and #25 (silver, the cache) included, goes on the switch, plus one cable to the router.
- **The router stays out of the cluster's data path.** It only handles internet, DHCP and DNS.
- **Wired becomes each machine's main link,** with Wi-Fi as the backup (route metrics swapped, as #25 already has).
- **Ray uses the wired addresses**, which are already reserved: `.10+N`.

**Hardware picked** (team, 2026-12-03; prices on Amazon that day, new):
- **Switch:** NETGEAR GS348, a fanless, metal, unmanaged 48-port gigabit switch at $249.99.
  - The managed GS348T had no new offer, so it was out.
  - TP-Link's TL-SG1048 ($219.99) was the alternative.
  - Tenda's TEG1050F ($159.99) was passed over for its short track record.
- **Cables:** 30 Cable Matters Cat6, snagless, bare copper (not CCA), at about $2 each: either the 5 ft five-colour 5-packs ($59.94 for 30) or the team's 4 ft 10-pack deal (~$63).
  - The cheapest no-name packs were passed over: no independent information, an unknown seller, and the CCA risk.
- **Ordered** (team, 2026-12-03):
  - NETGEAR GS348 48-port switch ([B071KWTT8N](https://www.amazon.com/dp/B071KWTT8N))
  - 3 packs of Ethernet cables ([B0F2RZF2Y5](https://www.amazon.com/dp/B0F2RZF2Y5))
  - 4 white Mac mini power cables ([B0GXKCKJDR](https://www.amazon.com/dp/B0GXKCKJDR)), so #29 and #30 can come back into use, which puts 31 Mac minis on the switch. That needs 32 Ethernet cables, counting the one to the router.
- **Installed** (2026-12-14): #0-#28 cabled into the GS348 by the team. Every port at 1000 Mb/s full duplex with no errors. Route metrics swapped fleet-wide (wired 100, Wi-Fi 200). 14 simultaneous iperf3 pairs each ran at 939-941 Mb/s, 13.16 Gb/s in total ([log](../../evidence/pending-playbook.md)).
- **One cluster on one switch.** Splitting the 29 machines into two Ray clusters on the same non-blocking switch gives no speed gain and stops any job from using all 29. A group can be set aside inside one cluster with Ray resource labels.

## Consequences

- **Good:** 940 Mb/s per machine to every other at once. Copying a model to every machine takes minutes, not hours. The Wi-Fi driver's faults no longer touch cluster traffic.
- **Bad / accepted trade-offs:**
  - Cost: a 48-port switch and about 30 Cat6 cables.
  - The switch is a single point of failure for the wired network. Wi-Fi stays up as the fallback, kept healthy by the watchdog.
  - Never connect two unmanaged switches in a loop: there's no loop protection, and a loop floods the whole LAN, router included.
- **Follow-up work:**
  - Swap the route metrics (wired 100, Wi-Fi 200) fleet-wide.
  - Point Ray at the wired addresses.
  - Re-measure with `health.py` and a throughput test.

## Differs from the blueprint?

No. The blueprint doesn't specify the Mac minis' network. It reverses [0013](./0013-ansible-baseline-with-ray-for-mac-minis.md)'s choice of Wi-Fi as the main link; the rest of 0013 stands.
