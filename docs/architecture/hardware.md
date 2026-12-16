---
status: current
last_verified: 2026-10-22
---

# Hardware

The physical rigs and the single source for the GPU inventory. GPU inventories verified with `nvidia-smi` over NetBird SSH on 2026-10-19, the rest of the platform on 2026-10-20, Rig 1's network link on 2026-10-22.

Printable sheets of the October hardware inventory are available for [Rig 1](../visuals/rig1.pdf) and [Rig 2](../visuals/rig2.pdf). See [status](../status.md) for live assignments.

## Rigs

| Rig | Role | State | Cards |
|---|---|---|---|
| Rig 1 (`ocs-intelligence-rig`) | Production inference | See [status](../status.md) | 8 × GTX 1070 (8 GB). Driver 580.178.04 (DKMS) on kernel 7.0.0-38 (2026-10-19) |
| Rig 2 (`ocs-intelligence-rig2`) | Development and test; proposed to serve students through Open WebUI ([0009](../decisions/0009-rig2-moe-behind-open-webui.md)) | Serving `qwen3.6:35b-a3b` on all 9 cards (2026-10-19). Every card is on PCIe gen 1 ×1 | 9: GPU 0 is a **GTX 1080 Ti** (11 GB, in place of a 1070 that shipped with a broken hybrid fan), GPUs 1–8 are GTX 1070 (8 GB). The ninth card (a 1070) was added 2026-10-19. Driver 580.178.04 (DKMS) on kernel 7.0.0-38 ([evidence](../../evidence/captures/2026-10-19-rig2-ninth-gpu-driver-580.md)) |

> **Card count, resolved.** The 2026-09-18 inventory of Rig 1 showed 7 cards. After the Sprint 3 rewire ([playbook](../../evidence/sprint3/2026-09-28-resolving-both-rigs.md)) all 8 work; the table below is the 2026-10-19 inventory and includes the 8th card (`GPU-4de8c392…`). Indices and bus numbers changed in the rewire, which is why workers pin by UUID.

## Platform

Both rigs checked read-only over NetBird SSH on 2026-10-20 ([evidence](../../evidence/captures/2026-10-20-rig-hardware-inventory.md)).

| | Rig 1 | Rig 2 |
|---|---|---|
| Motherboard | ASUS B250 Mining Expert, BIOS 0403 | ASUS B250 Mining Expert, BIOS 1001 (reflashed in Sprint 3) |
| CPU | Intel Celeron G3930, 2 cores, 2.9 GHz (llama.cpp builds take ~35 min) | Same |
| RAM | 16 GB: 2 × 8 GB DDR4 Corsair Vengeance LPX (`CMK8GX4M1A2400C16`) at 2133 MT/s | 8 GB: 1 stick, same part. With two, the board doesn't POST |
| Storage the OS sees | Samsung 860 EVO 250 GB SATA SSD | Samsung 860 EVO M.2 250 GB SATA SSD |
| Network | Onboard Intel I219-V Ethernet, wired. 1 Gb/s on 2026-10-22 ([evidence](../../evidence/captures/2026-10-22-rig1-gigabit-link.md)); it was 100 Mb/s on 2026-10-20 | Onboard Intel I219-V Ethernet, wired, 1 Gb/s |
| OS | Ubuntu 24.04.4 | Ubuntu 24.04.3 |
| GPU links | PCIe Gen1 ×1 risers, ~250 MB/s each. **No NVLink.** | Same |

The team reports a second SSD in each rig (480 GB in Rig 1, 256 GB in Rig 2). The OS doesn't see either one, so neither is usable yet.

Rig 1 used to be on school Wi-Fi over a USB 2.0 dongle, and couldn't reach PyPI then ([network](./network.md)). Whether the wired link changes that hasn't been checked.

## Power

As reported by the team on 2026-10-16 ([Sprint 3](../../evidence/sprint3/2026-09-28-resolving-both-rigs.md)) and 2026-10-20. Not checked on the machines, and which card is on which supply isn't recorded.

| | Rig 1 | Rig 2 |
|---|---|---|
| Supply 1 | 1800 W, brand unknown: 5 GPUs + board and CPU | 1800 W, brand unknown: 5 GPUs + board and CPU |
| Supply 2 | Antec 1300 W: 3 GPUs | EVGA 850 W (the team's best recollection; the label hasn't been read): 2 GPUs |
| Supply 3 | — | Antec 1300 W: 2 GPUs (one before the ninth card; the ninth is believed to be on this one) |

## GPU inventory (Rig 1)

Every 1070 on both rigs is an EVGA GTX 1070 FTW Hybrid (`08G-P4-6278`, PCI subsystem `3842:6278`): Pascal, compute capability 6.1 (`sm_61`), 8 GB GDDR5, 185 W power limit, hybrid water/air cooler.

| Index | UUID | PCI bus | Worker |
|---:|---|---|---|
| 0 | `GPU-a25606af-913d-22d1-5ebe-ecea656819cb` | `03:00.0` | B |
| 1 | `GPU-728d79b7-b5ed-e1ec-cf29-0572f97956ba` | `07:00.0` | A |
| 2 | `GPU-4de8c392-e998-738f-0078-d4d4e54fc2b0` | `0A:00.0` | B |
| 3 | `GPU-71f15481-4db3-9d2a-8d30-6e68dba08617` | `0B:00.0` | A |
| 4 | `GPU-2a70bbf9-ed03-162f-ddd5-c7ed42149d84` | `0C:00.0` | B |
| 5 | `GPU-fb4eb983-84aa-664f-b97d-94b12caffb37` | `0D:00.0` | A |
| 6 | `GPU-bc07dc85-473b-9927-538e-986f80b80486` | `0E:00.0` | B |
| 7 | `GPU-24899ea8-3258-0dd0-5aa4-6ef9104cdc68` | `0F:00.0` | A |

The Worker column shows the October 19 assignments. See [configuration](../reference/configuration.md#workers-rig-etcocs-intelligenceworker-env) for the current worker templates. The September 18 inventory also recorded topology with `nvidia-smi topo -m`.

Workers pin their GPUs by UUID, not index, so re-cabling can't silently reassign cards ([worker env](../reference/configuration.md#workers-rig-etcocs-intelligenceworker-env)).

## GPU inventory (Rig 2)

From `nvidia-smi` on 2026-10-19 ([evidence](../../evidence/captures/2026-10-19-rig2-ninth-gpu-driver-580.md)). The worker uses all nine, in this order. GPU 0 is an EVGA GTX 1080 Ti SC Black Edition (`11G-P4-6393`, subsystem `3842:6393`): 11 GB GDDR5X, 250 W power limit, iCX air cooler, not a hybrid.

| Index | Card | UUID | PCI bus |
|---:|---|---|---|
| 0 | GTX 1080 Ti (11 GB) | `GPU-51bb095a-33b3-54e1-8673-58f98f275bc0` | `01:00.0` |
| 1 | GTX 1070 | `GPU-83daccf4-1ff0-6fa0-19c3-d424e6aa2a97` | `04:00.0` |
| 2 | GTX 1070 | `GPU-5564a0bd-3c8d-fe31-5675-aaba5effb805` | `08:00.0` |
| 3 | GTX 1070 (added 2026-10-19) | `GPU-8e7ca25c-e499-1818-e488-3ba4a78b70b1` | `0B:00.0` |
| 4 | GTX 1070 | `GPU-ee8e7563-ecfb-d5ee-0f36-74b5bd76ddaf` | `0C:00.0` |
| 5 | GTX 1070 | `GPU-69f0a712-56fc-d954-265f-8469c2a21c9d` | `0D:00.0` |
| 6 | GTX 1070 | `GPU-2b6607e6-a556-543b-4c88-d7ddb156b184` | `0E:00.0` |
| 7 | GTX 1070 | `GPU-64ccc864-2ced-25a4-64bc-f23cd1f108dc` | `0F:00.0` |
| 8 | GTX 1070 | `GPU-a512d941-05b9-654c-b47c-8cc3b03bfa1a` | `10:00.0` |

## Mac minis

As reported by the team on 2026-10-30. Not checked on the machines. The Mac minis have their own corner of the room, which holds only them plus a monitor and keyboard for the `mastermac`, the only one with a UI. There are **33**, numbered 0–32 on Post-its. #0 is the `mastermac`. **In use: #0–#28.** #29 and #30 are out for lack of power cables (team, 2026-11-30). Four were ordered on 2026-12-03, with the cluster's 48-port switch ([decision 0016](../decisions/0016-wired-gigabit-for-the-mac-mini-cluster.md)). Two spares replace dead machines: the one first labelled 32 is now `ocs-intelligence-macmini-11` (the original #11's installer found no disk, 2026-11-30), and the one first labelled 31 is now `ocs-intelligence-macmini-26` (the original #26 doesn't boot, 2026-11-19). Their Post-its were relabelled 11 and 26 (team, 2026-12-01), so every Post-it matches its hostname. The team's serial-to-number table, reported 2026-11-13, is kept local and gitignored (`infra/macmini/macminis.csv`). That count replaces the earlier "32, 31 left to flash". How they were installed: [flash the Mac minis](../operations/flash-mac-minis.md). How far along they are: [status](../status.md).

**Disks** (checked 2026-12-16, `lsblk`): every Mac mini, #0 included, has a 1 TB 5,400 RPM laptop hard disk (`APPLE HDD HTS541010A9E662`), not an SSD. Large models must be loaded fully into RAM (`--no-mmap`), because paging weights in from this disk stalls generation.

**Placement and heat** (team, 2026-12-16): the Mac minis lie flat in racks, six side by side per rack, about 1.5 in apart. Each one's rear exhaust points at the next machine. Under sustained load (2026-12-15), 15 of them reached 95-100 °C with their fans at the 4,800 RPM maximum and slowed their CPUs to 1.5-2.1 GHz. That was about 20% slower than the cool ones ([capture](../../evidence/captures/2026-12-16-macmini-qwen35-4b-benchmark.md)). The 2014 Mac mini draws air in through the gap around its base and blows it out of the rear vent, so the likely cause is that they're breathing each other's exhaust.

## Why the hardware matters

- **8 GB per card** limits model size. A 27B Q4 model (~16.8 GB) needs several cards.
- **x1 risers and no NVLink** make every cross-card transfer slow. Splitting a model across more cards adds a hop per token ([decision 0003](../decisions/0003-5-plus-2-gpu-split.md)).
- **Pascal** rules out CUDA 13 and stock vLLM ([decision 0001](../decisions/0001-llama-cpp-over-vllm.md)).
- **Used parts** have no known history. Each card must be proven under sustained load (thermal paste, power rails, risers).
