---
status: current
last_verified: 2026-12-15
---

# Status

The December 15 rollout verified Service B and its Open WebUI integration. See [Bonsai latency](./operations/bonsai-latency.md). Other components retain their earlier verification dates.

Rig 1 and EC2 were checked over NetBird SSH on **2026-12-10** for the Inkling cutover (see [pending playbook](../evidence/pending-playbook.md#2026-12-10-inkling-2-mini-worker-a-cutover)). Previously they were checked on **2026-11-30** for the [Bonsai cutover](../evidence/captures/2026-11-30-single-gpu-bonsai.md) and [context expansion](../evidence/captures/2026-11-30-bonsai-context-expansion.md). Rig 2's InferSSD API and both workers were checked over NetBird SSH on **2026-12-07**. See the [release comparison](../evidence/pending-playbook.md#2026-12-07-rig-2-inferssd-release-comparison) and the [last full hardware inventory](../evidence/captures/2026-10-19-rig2-ninth-gpu-driver-580.md).

**How it works:** [architecture overview](./architecture/overview.md) · **Where things are:** [hosts](./reference/hosts.md), [configuration](./reference/configuration.md), [hardware](./architecture/hardware.md) · **How we got here:** [deployment log](../evidence/captures/2026-09-18-rig1-deployment-log.md) · **What's next:** [roadmap](./project/roadmap.md)

## Components

The [public API key cutover](../evidence/captures/2026-12-02-key-service-cutover.md) was verified on **2026-12-02**. Earlier hardware and performance checks retain their original dates.

| Component | Status |
|---|---|
| CUDA 12.6 toolkit on rig (`sm_61`/Pascal support) | ✅ Installed, verified |
| `llama.cpp` CUDA runtimes | ✅ Worker B uses a separate PrismML build for Pascal (2026-11-30). See [workers](./architecture/workers.md#runtime-llamacpp) |
| Model files (`/srv/ocs-intelligence/models/`) | ✅ Bonsai checksum verified and both retired Gemma 4 GGUFs removed (2026-11-30) |
| Worker A (`inkling2-mini:26b`, 4 GPUs, port 8081) | ✅ Inkling 2 Mini UD-IQ4_XS. The live slot reports the expanded context in the [API model table](./reference/api.md). A direct request passed after expansion on 2026-12-10. The cutover test generated about 2.0 tok/s. |
| Worker B (`bonsai2.5:27b`, 3 GPUs, port 8082) | Running on GPUs 6, 2 and 0 with MTP, one 81,920-token slot and cross-request checkpoints. [Evidence](../evidence/captures/2026-12-15-bonsai-latency.md) |
| Ollama (old single-worker path) | 🛑 Stopped (freed for the two new workers) |
| FastAPI orchestrator (on the rig, `:9000`) | ✅ Running, healthy; routes both models |
| EC2 admission gateway (`127.0.0.1:9100`) | ✅ Running behind LiteLLM with four model lanes (the Mac mini lane since 2026-12-17) and a private credential per hop |
| EC2 key service | ✅ LiteLLM and PostgreSQL authenticate keys and record usage. The shared credential was revoked. Scheduled backups await encrypted storage verification. |
| EC2 Nginx `/v1/` route | ✅ Public model list and chat completions go to LiteLLM. Since 2026-12-07 `/` serves Open WebUI **on EC2**, behind OCS sign-in ([evidence](../evidence/captures/2026-12-07-open-webui-ec2-cutover.md)). |
| Open WebUI | ✅ On EC2 since 2026-12-07 (full `v0.11.4` image since 2026-12-07 19:14 UTC, compose, `127.0.0.1:3000`, [evidence](../evidence/captures/2026-12-08-open-webui-full-image.md)). People sign in with their OCS account ([0017](./decisions/0017-open-webui-sign-in-with-ocs-accounts.md)); guests are refused. Its one connection is LiteLLM on `127.0.0.1:4000`, and every model is listed for every user (four since 2026-12-17). Its own API keys are off. The old Rig 1 container still runs but gets no traffic. |
| Rig 2 worker (`qwen3.6:35b-a3b` MoE, GPUs 1–8, port 8081) | ✅ Running, healthy (checked 2026-12-04). `worker.env` pins the 8 GTX 1070s (`524288` context, `PARALLEL=2`); GPU 0 moved to `inferssd-systemd` ([evidence](../evidence/captures/2026-12-03-rig2-inferssd-inspection.md)). Earlier 9-GPU check measured ~27.7 tok/s ([0009](./decisions/0009-rig2-moe-behind-open-webui.md)) |
| Rig 2 `inferssd-systemd` (`Qwen3.8-Flash-Next-IQ4_XS`, GPU 0, port 8080) | ✅ Running inside Docker on native InferSSD `261203.454` with one 12,288-token slot, a `q8_0` KV cache, and reasoning disabled by default for coding. Verified the API from Rig 2 host loopback on 2026-12-07. [Access and reasoning opt-in](./guides/netbird-access.md#use-the-rig-2-inferssd-api) · [Launcher](../infra/rig2/inferssd-start.sh) |
| Rig 2 orchestrator (`:9000`, one model) | ✅ Routes the Rig 2 model with a private integration credential. Its direct route rejects the revoked shared key. |
| LiteLLM admin site | ✅ Public HTTPS sign-in with admin-only management. [Operator access](./operations/api-keys.md#operator-access) · [Verification](../evidence/captures/2026-12-03-litellm-admin-site.md) |
| Mac mini model (`qwen3.5:4b`, workers #1-#30, front door on #0) | ✅ Since 2026-12-17: all 30 `ocs-llm` healthy, public chat and streaming pass (`ocs_ai_check.py`: all passed; first token 2.2 s, ~5 tok/s). [0019](./decisions/0019-mac-mini-model-in-the-public-api.md) · [setup](./operations/set-up-mac-minis.md#the-public-mac-mini-model) |
| Cluster dashboard `https://ai.opencodingsociety.com/cluster/` | ✅ Since 2026-12-17, OCS sign-in, served from #0 over NetBird ([network](./architecture/network.md#the-path)). The OCS LAN is reachable from NetBird laptops through #0 ([the LAN from anywhere](./architecture/network.md#the-ocs-lan-from-anywhere)) |
| **Open issue:** Worker A throughput | ⚠️ The first Inkling request was slow; measure representative workloads before tuning. |

## Historical issue: Qwen Worker A throughput

This section describes the former Qwen worker, not Inkling. Measured numbers are in the [deployment log](../evidence/captures/2026-09-18-rig1-deployment-log.md#measured-performance-live-worker-direct). Two candidate explanations, not yet root-caused:

1. **Missing NCCL.** The build warned that without NCCL, multi-GPU reductions fall back to a slower path. Installing NCCL would need ~474 MB of downloads, and only CUDA 13.3/13.4-linked packages are available, not CUDA 12.6 (a version-mismatch risk). **NCCL is deferred** until after the public `/v1/` path is live.
2. **One short, cold request isn't representative.** Only one very short prompt went through Worker A. `llama-bench` (already built and installed) would give a cleaner, repeatable number that separates decode speed from prompt processing and warm-up.

**Update, 2026-11-03:** the second explanation is ruled out. Repeated worker-direct runs on the current 4-GPU Worker A give the same 8.7 tok/s ([evidence](../evidence/captures/2026-11-03-rig1-speed-tuning.md)), so the number is real. NCCL still hasn't been tried. During those runs Worker A's cards intermittently reported the software power cap (`0x4`, about 190 W). Whether that limits speed hasn't been tested. Until this is resolved, Worker A remains below the baseline for free generation ([decision 0003](./decisions/0003-5-plus-2-gpu-split.md)).

## Other things worth knowing

- **Rig 1 ran out of host memory repeatedly.** The kernel's OOM killer stopped `llama-server` 8 times from 2026-10-20 to 2026-11-02, dropping any requests in progress each time. Both workers now cap their prompt cache at 4 GB (2026-11-03). That's the likely fix, but it hasn't been proven under real load: check `journalctl -k | grep 'Out of memory'` after the next busy class ([evidence](../evidence/captures/2026-11-03-rig1-speed-tuning.md)).
- **NetBird SSH to EC2 works again** (2026-10-29, from a macOS client on NetBird 0.82.0; it failed on 2026-10-20 from 0.77.1). `scp` doesn't (`Received message too long`): copy files with `tar -cf - … | ssh … 'tar -xf - -C …'`.
- **Mac minis: all 28 set up** (checked 2026-12-01 with [`health.py`](../infra/macmini/health.py): 27 of 28 OK, #27 has a reboot pending): #1–#28, each on its DHCP reservation (Wi-Fi `.50+N`, wired `.10+N`), with wired as the main link through the GS348 switch and Wi-Fi as backup (since 2026-12-14: every port at 1 Gb/s full duplex, 14 pairs at once at 939-941 Mb/s each; [log](../evidence/pending-playbook.md)), NetBird connected, Ray 2.60.0, and clocks synced over plain NTP. #11 and #26 are spares replacing dead originals; their Post-its were relabelled to match ([set up the Mac minis](./operations/set-up-mac-minis.md), [log](../evidence/pending-playbook.md)). #0 (`mastermac`) is the cluster head (2026-12-08): desktop with a live cluster wallpaper and cockpit, Prometheus and Grafana on localhost, and an Ansible control node whose key is on all 29 ([guide](./guides/mastermac-desktop.md)). #29 and #30 set up on 2026-12-14 (full playbook from #0, NetBird connected, on their reservations); `health.py` on #0 that day: 31 of 31 OK ([log](../evidence/pending-playbook.md)). **Ray cluster up since 2026-12-15:** head on #0 (no tasks), workers #1–#30 on their wired addresses as systemd units, token auth on; 31 nodes, 120 CPUs; objects move between nodes at 117 MB/s; about 4.3 TFLOP/s FP32 matmul in total ([how](./operations/set-up-mac-minis.md#the-ray-cluster), [log](../evidence/pending-playbook.md)). **LLMs on the cluster** (tests only, nothing serving): 8 models measured on HumanEval+/MBPP+ on 2026-12-16/17. Small models give 118-358 tok/s across 30 nodes. The MoE models on 2-node pairs give Qwen3.6-35B-A3B 89% / Gemma 4 26B-A4B 93% HumanEval+ at about 44 tok/s total ([capture](../evidence/captures/2026-12-17-macmini-model-sweep.md)). **Known issue:** the `wl` Wi-Fi can get stuck (no rejoin, or associated but the router unreachable) until Wi-Fi is restarted (#7, #18, #4, #1 so far): `health.py --fix-wifi`; the `ocs-wifi-watchdog` timer now does this on its own. Where they are: [hardware](./architecture/hardware.md#mac-minis).
- **Both rigs' Ethernet links at 1 Gb/s.** Rig 1 was at 100 Mb/s on 2026-10-20 and was at 1 Gb/s on 2026-10-22, after six link drops that morning ([evidence](../evidence/captures/2026-10-22-rig1-gigabit-link.md)). Rig to rig, `iperf3` measures line rate, 934 Mb/s each way ([evidence](../evidence/captures/2026-10-22-rig-to-rig-iperf3.md)). **Internet is the bottleneck:** about 60–90 Mb/s each way, shared by both rigs, capped upstream of the router, most likely at the Mac mini's Wi-Fi link to the school network (2026-10-23, [evidence](../evidence/captures/2026-10-23-rig-internet-throughput.md), [network](./architecture/network.md#the-ocs-lan)).
- **Other class groups share the rigs' LAN.** The orchestrators bind on port 9000, and neighboring devices may be able to reach those ports. The rigs require private integration credentials. See [network](./architecture/network.md#the-ocs-lan).
- **Both rigs take kernel updates automatically** (unattended upgrades). On 2026-10-19 Rig 2 rebooted into a new kernel that its prebuilt 550 driver didn't cover and served on CPU until the driver was moved to 580 with DKMS, the setup Rig 1 already had ([evidence](../evidence/captures/2026-10-19-rig2-ninth-gpu-driver-580.md)). After any rig reboot, check `nvidia-smi` and the worker log for `no usable GPU found`.
- **Rig disk usage grew by ~4.3 GB.** That's `apt`'s package cache from the CUDA install (`/var/cache/apt/archives/`). It's safe to clear with `apt-get clean`. The rig had 139 GB free on 2026-10-20, so this isn't urgent.
- **EC2 disk is about 61% used** (~19 GB free of 48 GB) after removing the unused Kasm 1.16.0.
- **Ollama is stopped, not removed.** See [runbook: roll back](./operations/runbook.md#6-roll-back).
- Rig port 9000 is reachable over NetBird from EC2 and `outbound-only` operator peers only (NetBird policies applied 2026-10-15, [evidence](../evidence/captures/2026-10-15-netbird-access-policies.md)). Operators can still skip the wait line.
- **Installed package versions:** the rig orchestrator runs on Ubuntu's `python3-fastapi` 0.101.0, `python3-uvicorn` 0.27.1, and `python3-httpx` 0.26.0 (PyPI is unreachable from the rig). The EC2 gateway venv came from PyPI (FastAPI 0.141.1).
- **Coding clients** completed a scratch edit through the public endpoint. See [Coding with OCS](./guides/coding-with-ocs.md) for setup and verification results.

## Next steps

In rough priority order. The full list is in the [roadmap](./project/roadmap.md#planned-not-built).

1. **Issue student keys.** Operators can create individual keys using the [key operations guide](./operations/api-keys.md).
2. **Inkling Worker A throughput** needs representative measurement.
3. **Backups.** Confirm encrypted EC2 storage before enabling the timer.
4. **Housekeeping:** `apt-get clean` on the rig.

## Updating this page

When you check the live system, update the tables above and `last_verified`. Record what you measured or changed as a new dated file in [`evidence/`](../evidence/evidence.md) and link it here. Don't paste configs or inventories here. Link to their canonical docs ([conventions](./conventions.md#the-rules)).
