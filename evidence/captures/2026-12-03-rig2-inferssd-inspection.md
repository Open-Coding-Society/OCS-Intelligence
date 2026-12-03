---
date: 2026-12-03
---

# Rig 2: `inferssd` inspection

Read-only inspection of `ocs-intelligence-rig2` over NetBird SSH (`netbird ssh root@ocs-intelligence-rig2`) to document the active `inferssd` setup alongside `ocs-llama.service` and `ocs-orchestrator.service`.

## Summary

- **`inferssd-systemd` Docker container** (image `inferssd-img`, `Restart=unless-stopped`, bridge network) is running `inferssd 0.1.5 (261118.294.da97fc9)` on **GPU 0** (GTX 1080 Ti, `GPU-51bb095a-33b3-54e1-8673-58f98f275bc0`, using 11,094 MiB / 11,264 MiB VRAM).
- **Model served:** `Qwen3.8-Flash-Next-IQ4_XS` (3 shards, 91 GiB total, `n_params=176,943,899,520`, `n_ctx_train=262144`), launched via `/root/start.sh` in `pts/0` with `--context 8192`.
- **`ocs-llama.service` (`qwen3.6:35b-a3b`)** is still running on `127.0.0.1:8081` (up since 2026-11-20), but `/etc/ocs-intelligence/worker.env` now pins it to **GPUs 1–8** (the 8 GTX 1070s, `TENSOR_SPLIT=1,1,1,1,1,1,1,1`), leaving GPU 0 dedicated to `inferssd-systemd`.
- **`ocs-orchestrator.service`** continues running on `0.0.0.0:9000`, polling `127.0.0.1:8081/health`.
- **Host port forwarding quirk:** Docker maps `127.0.0.1:8080->8080/tcp`, but `inferssd-server` binds `--host 127.0.0.1 --port 8080` *inside* the container's bridge network namespace. `curl http://127.0.0.1:8080/health` from the host returns empty, while `curl http://127.0.0.1:8080/health` inside `inferssd-systemd` returns `{"status":"ok"}`.
- **Host resources:** Rig 2 now has 15 GiB RAM (`Mem: 15Gi`, `Swap: 4.0Gi`), and `/dev/sda2` (Samsung SSD 860 EVO M.2 250 GB) is at 90% (192 GiB used / 24 GiB free). A second 250 GB SATA SSD (`sdb`, Samsung SSD 860 EVO) is visible in `lsblk` but unmounted.

## Host state (`ocs-intelligence-rig2`)

### Docker containers (`docker ps -a`)

```text
CONTAINER ID   IMAGE                                  COMMAND                  CREATED       STATUS                     PORTS                      NAMES
22112cbcace0   inferssd-img                           "/opt/nvidia/nvidia_…"   2 weeks ago   Up 12 days                 127.0.0.1:8080->8080/tcp   inferssd-systemd
f5dd476e158a   inferssd-img                           "/opt/nvidia/nvidia_…"   2 weeks ago   Exited (137) 2 weeks ago                              inferssd-fixed
fe4919beb7a1   inferssd-img                           "/opt/nvidia/nvidia_…"   3 weeks ago   Exited (0) 2 weeks ago                                inferssd
e20a636807f0   nvidia/cuda:12.8.1-devel-ubuntu24.04   "/opt/nvidia/nvidia_…"   4 weeks ago   Exited (127) 4 weeks ago                              gpu0
f4bfcadd1b70   nvidia/cuda:12.8.1-devel-ubuntu24.04   "/opt/nvidia/nvidia_…"   4 weeks ago   Exited (0) 4 weeks ago                                condescending_proskuriakova
7adc51b8e40f   6a06111c3b0a                           "/bin/bash"              4 weeks ago   Exited (127) 4 weeks ago                              ssd-inference
```

### Container config (`docker inspect inferssd-systemd`)

- **Image:** `inferssd-img` (CUDA 12.8.1 devel Ubuntu 24.04 base + 18 GB layer)
- **RestartPolicy:** `unless-stopped`
- **NetworkMode:** `bridge`
- **DeviceRequests:** `DeviceIDs: ["0"]`, `Capabilities: [["gpu"]]`
- **Mounts:**
  - Volume `inferssd-data` (`/var/lib/docker/volumes/inferssd-data/_data`) → `/root/.local/share/inferssd`
  - Anonymous volume → `/srv`
  - Bind `/sys/fs/cgroup` → `/sys/fs/cgroup` (RW, for systemd inside the container)

### GPUs (`nvidia-smi`)

```text
0, NVIDIA GeForce GTX 1080 Ti, 11101 MiB, 11264 MiB
1, NVIDIA GeForce GTX 1070, 5992 MiB, 8192 MiB
2, NVIDIA GeForce GTX 1070, 7004 MiB, 8192 MiB
3, NVIDIA GeForce GTX 1070, 6670 MiB, 8192 MiB
4, NVIDIA GeForce GTX 1070, 5992 MiB, 8192 MiB
5, NVIDIA GeForce GTX 1070, 5992 MiB, 8192 MiB
6, NVIDIA GeForce GTX 1070, 5992 MiB, 8192 MiB
7, NVIDIA GeForce GTX 1070, 7038 MiB, 8192 MiB
8, NVIDIA GeForce GTX 1070, 6066 MiB, 8192 MiB
```

Compute processes:

- PID `85117` (`inferssd-server`): `11094 MiB` on GPU 0
- PID `1432` (`/opt/llama.cpp/bin/llama-server`): GPUs 1–8 (`5980`–`7026 MiB` each)

### Host `ocs-llama` and `ocs-orchestrator`

`/etc/ocs-intelligence/worker.env` (API key omitted):

```ini
CUDA_VISIBLE_DEVICES=GPU-83daccf4-1ff0-6fa0-19c3-d424e6aa2a97,GPU-5564a0bd-3c8d-fe31-5675-aaba5effb805,GPU-8e7ca25c-e499-1818-e488-3ba4a78b70b1,GPU-ee8e7563-ecfb-d5ee-0f36-74b5bd76ddaf,GPU-69f0a712-56fc-d954-265f-8469c2a21c9d,GPU-2b6607e6-a556-543b-4c88-d7ddb156b184,GPU-64ccc864-2ced-25a4-64bc-f23cd1f108dc,GPU-a512d941-05b9-654c-b47c-8cc3b03bfa1a
DEFAULT_MODEL_GGUF=/srv/ocs-intelligence/models/qwen3.6-35b-a3b-ud-q4_k_xl.gguf
DEFAULT_MODEL_ID=qwen3.6:35b-a3b
CONTEXT_SIZE=524288
TENSOR_SPLIT=1,1,1,1,1,1,1,1
PARALLEL=2
LLAMA_EXTRA_ARGS=-ub 1024
```

## Inside `inferssd-systemd`

### Launch scripts and wrapper

`/root/start.sh`:

```bash
#!/bin/bash

model=/root/.local/share/inferssd/models/bartowski--Qwen3.8-Flash-Next-GGUF/Qwen3.8-Flash-Next-IQ4_XS/Qwen3.8-Flash-Next-IQ4_XS-00001-of-00003.gguf
exec /root/.local/bin/inferssd cli -m "$model" --context 8192 "$@"
```

`/root/.local/bin/inferssd`:

```sh
#!/bin/sh
export INFERSSD_HOME=${INFERSSD_HOME:-/root/.local/share/inferssd}
export CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES-GPU-51bb095a-33b3-54e1-8673-58f98f275bc0}
export INFERSSD_RESOURCES=${INFERSSD_RESOURCES:-/root/.local/share/inferssd/verify-v015.1pPXNv/home/releases/source.spqO0TuE/engine-resources.json}
exec /root/.local/share/inferssd/verify-v015.1pPXNv/home/releases/source.spqO0TuE/venv/bin/inferssd "$@"
```

### Active `inferssd-server` runtime

`inferssd cli` runs in `pts/0` (not as a systemd unit inside the container) and spawns `inferssd-server` inside a transient `systemd-run --scope` (`MemoryMax=16611004416`, `MemorySwapMax=0`, `Delegate=yes`):

```text
/root/.local/share/inferssd/verify-v015.1pPXNv/home/releases/source.spqO0TuE/source/build-linux-cuda/bin/inferssd-server
  -m /root/.local/share/inferssd/models/bartowski--Qwen3.8-Flash-Next-GGUF/Qwen3.8-Flash-Next-IQ4_XS/Qwen3.8-Flash-Next-IQ4_XS-00001-of-00003.gguf
  --ssd-settings /root/.local/share/inferssd/state/runs/c3d2174225034de8b9da0191517d5130/settings.ssd
  --ssd-telemetry /root/.local/share/inferssd/state/runs/c3d2174225034de8b9da0191517d5130/native-events.jsonl
  --mmap --no-repack --fit off --no-warmup -ngl 99
  -c 8192 -b 8192 -ub 8192 -t 1 -tb 1
  --cache-disk /root/.cache/inferssd/prompts/Qwen3.8-Flash-Next-IQ4_XS --cache-disk-mib 16384
  --host 127.0.0.1 --port 8080 -np 1 --defer-experts --ctx-checkpoints 1
```

Measured placement costs in `settings.ssd`:

```text
place.costs = "drive_gbps=0.56570200000000004,link_gbps=0.19987099999999999,pageable_gbps=0.199768"  # NVIDIA GeForce GTX 1080 Ti host-to-device pinned 0.20 GB/s at 64 MiB, pageable 0.20 GB/s at 64 MiB; Samsung SSD 860 reads 0.57 GB/s with 1 MiB reads at QD 8
```

### Models on disk inside `inferssd-systemd`

- `/root/.local/share/inferssd/models/bartowski--Qwen3.8-Flash-Next-GGUF/Qwen3.8-Flash-Next-IQ4_XS/` (3 shards, 91 GiB total)
- `/root/.local/share/inferssd/models/google--gemma-4-E4B-it-qat-q4_0-gguf/`
- `/root/gemma-4-12b-it-IQ4_XS.gguf` (6.4 GB)

### Health and model list (inside container)

`curl -s http://127.0.0.1:8080/health`:

```json
{"status":"ok"}
```

`curl -s http://127.0.0.1:8080/v1/models`:

```json
{"models":[{"name":"Qwen3.8-Flash-Next-IQ4_XS-00001-of-00003.gguf","model":"Qwen3.8-Flash-Next-IQ4_XS-00001-of-00003.gguf","modified_at":"","size":"","digest":"","type":"model","description":"","tags":[""],"capabilities":["completion"],"parameters":"","details":{"parent_model":"","format":"gguf","family":"","families":[""],"parameter_size":"","quantization_level":""}}],"object":"list","data":[{"id":"Qwen3.8-Flash-Next-IQ4_XS-00001-of-00003.gguf","aliases":[],"tags":[],"object":"model","created":1796322120,"owned_by":"llamacpp","meta":{"vocab_type":2,"n_vocab":248320,"n_ctx_train":262144,"n_embd":2560,"n_params":176943899520,"size":97670812160}}]}
```
