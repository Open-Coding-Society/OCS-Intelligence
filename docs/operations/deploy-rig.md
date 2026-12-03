---
status: draft
last_verified: 2026-09-18
---

# How to deploy the rig (workers + orchestrator)

Builds llama.cpp for Pascal and brings up Worker A, Worker B, and the orchestrator on a GPU rig. These are the steps **as actually deployed on Rig 1** (2026-09-17), with the fixes found along the way. The original plan is in the [archived handoff](../archive/cursor-handoff.md).

> **Draft:** nobody has re-run this from scratch yet. The blueprint's Week 1 exit is "anyone can reinstall from scratch", so run it on Rig 2, then fix this doc and set it to `current`.

Paths, ports, and unit names: [hosts](../reference/hosts.md). Env vars: [configuration](../reference/configuration.md).

## Rig 2: one script

Rig 2 has a different layout: a single worker serves one model across **every** GPU on `127.0.0.1:8081`, with no Worker B. The orchestrator runs in front of it with Worker B turned off. `setup.sh` installs `qwen3.8:27b`. Rig 2 now runs `qwen3.6:35b-a3b` instead ([0009](../decisions/0009-rig2-moe-behind-open-webui.md)); see [switching the model](#switching-rig-2s-model) below. [`infra/rig2/setup.sh`](../../infra/rig2/setup.sh) automates steps 1–4 below for that layout. It installs CUDA 12.6, builds llama.cpp, pulls the model with `ollama pull`, writes `/etc/ocs-intelligence/worker.env` from `nvidia-smi`, and starts `ocs-llama.service`:

```bash
git pull && sudo ./infra/rig2/setup.sh
```

It is safe to re-run. Overrides (`CONTEXT_SIZE`, `LLAMA_CPP_REF`, `REBUILD`, `MODEL`) are listed at the top of the script. It was run on Rig 2 on 2026-10-15, and the default `CONTEXT_SIZE=262144` fits (about 5–6 GiB per card) ([evidence](../../evidence/captures/2026-10-15-rig2-inference-fix.md)).

**Keep port 8081 free.** If anything else binds it, even `python3 -m http.server`, `ocs-llama` crash-loops with `couldn't bind HTTP server socket`. Check with `ss -ltnp | grep 8081`.

Then the orchestrator. Rig 2 can reach PyPI, so a plain venv works:

```bash
mkdir -p /opt/ocs-orchestrator /etc/ocs-orchestrator /var/lib/ocs-orchestrator
cp -r orchestrator /opt/ocs-orchestrator/
python3 -m venv /opt/ocs-orchestrator/.venv
/opt/ocs-orchestrator/.venv/bin/pip install -r /opt/ocs-orchestrator/orchestrator/requirements.txt
install -m 0600 infra/rig2/orchestrator.env.template /etc/ocs-orchestrator/orchestrator.env
# edit it: WORKER_API_KEY from /etc/ocs-intelligence/worker.env, PUBLIC_API_KEYS = the keys callers (Open WebUI) will send
install -m 0644 infra/rig2/ocs-orchestrator.service /etc/systemd/system/
systemctl daemon-reload && systemctl enable --now ocs-orchestrator
curl -s localhost:9000/readyz      # {"status":"ready"}
```

### Switching Rig 2's model

The unit reads everything model-specific from `/etc/ocs-intelligence/worker.env`. To serve another GGUF, download it into `/srv/ocs-intelligence/models/` (mode `0644`) and check its SHA-256 against Hugging Face. Then edit `DEFAULT_MODEL_GGUF`, `DEFAULT_MODEL_ID`, `CONTEXT_SIZE`, `TENSOR_SPLIT`, `PARALLEL` and `LLAMA_EXTRA_ARGS` in `worker.env`, set the same ID as `GROUP_A_MODEL_ALIAS` in the orchestrator env, and restart both services. What Rig 2 runs now:

```bash
DEFAULT_MODEL_GGUF=/srv/ocs-intelligence/models/qwen3.6-35b-a3b-ud-q4_k_xl.gguf
DEFAULT_MODEL_ID=qwen3.6:35b-a3b
CONTEXT_SIZE=524288          # shared by the slots: 2 x 262144, the model's maximum
PARALLEL=2
TENSOR_SPLIT=11,8,8,8,8,8,8,8,8   # GPU 0 is the 11 GB 1080 Ti; 9 cards since 2026-10-19
LLAMA_EXTRA_ARGS=-ub 1024
```

`GROUP_B_MODEL_ALIAS=` is empty in the template on purpose. That drops Worker B, so `/v1/models` lists only `qwen3.8:27b`. Set `PUBLIC_API_KEYS` to the private integration credentials. An empty allowlist denies access.

## Before you start

- A root shell on the rig ([NetBird access](../guides/netbird-access.md)). Use one persistent session, because steps take over an hour.
- Ubuntu 24.04, NVIDIA driver installed, `nvidia-smi` shows every card.
- A copy of this repo on the rig, or `scp` access to copy `infra/rig/` and `orchestrator/`.
- Expect slow downloads: CUDA is ~4.5 GB (about 80 min on school Wi-Fi). If an `apt` process hangs on a DNS failure, kill it and clear the `dpkg` lock before retrying.

## 1. CUDA 12.6

CUDA 13 dropped Pascal (`sm_61`), so install 12.6 even if another CUDA is already present.

```bash
apt-get update && apt-get install -y cmake git build-essential wget
wget https://developer.download.nvidia.com/compute/cuda/repos/ubuntu2404/x86_64/cuda-keyring_1.1-1_all.deb -O /tmp/cuda-keyring.deb
dpkg -i /tmp/cuda-keyring.deb && apt-get update
apt-get install -y cuda-toolkit-12-6
/usr/local/cuda-12.6/bin/nvcc --version
```

## 2. Build llama.cpp for `sm_61`

About 35 minutes on 2 cores. Point CMake at the 12.6 `nvcc` explicitly.

```bash
mkdir -p /opt/llama.cpp && cd /opt/llama.cpp
[ -d src ] || git clone --depth=1 https://github.com/ggml-org/llama.cpp.git src
cd src && rm -rf build
cmake -S . -B build -DGGML_CUDA=ON \
  -DCMAKE_CUDA_COMPILER=/usr/local/cuda-12.6/bin/nvcc \
  -DCUDAToolkit_ROOT=/usr/local/cuda-12.6 \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_ARCHITECTURES=61
cmake --build build --config Release --parallel "$(nproc)"
mkdir -p /opt/llama.cpp/bin
install -m 0755 build/bin/llama-server build/bin/llama-bench /opt/llama.cpp/bin/
/opt/llama.cpp/bin/llama-server --list-devices     # every GPU should appear
```

Record the commit (`git rev-parse --short HEAD`). Worker A's recorded commit is `972d231`. **Keep `/opt/llama.cpp/src/build`:** the installed binary's RUNPATH points into it.

### Worker B's PrismML runtime

Bonsai's PTQ1_0 packing uses the [PrismML fork](https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF#which-llamacpp-runs-which-file). [Stage the runtime](../../infra/rig/stage-bonsai.sh) in a separate directory while the existing workers are running:

```bash
bash infra/rig/stage-bonsai.sh runtime
```

## 3. Model files

Worker A's model: symlink Ollama's blob instead of copying ~17 GB. Blob hash: [hosts](../reference/hosts.md#model-files).

```bash
mkdir -p /srv/ocs-intelligence/models /var/lib/ocs-intelligence /etc/ocs-intelligence
B=/usr/share/ollama/.ollama/models/blobs
ln -sf $B/sha256-f5f1dd8920d417aac2718b0bda3403da274301efdd6760b4f0f4b864ff2ad57d /srv/ocs-intelligence/models/qwen3.8-27b-q4_k_m.gguf
```

The staging script downloads and verifies Worker B's [Bonsai checkpoint](https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF/blob/main/Ternary-Bonsai-2.5-27B-PTQ1_0-mtp.gguf) before moving it into place:

```bash
bash infra/rig/stage-bonsai.sh model
```

## 4. Workers

```bash
openssl rand -hex 24                     # the worker secret; used in 3 env files
cp infra/rig/worker-a.env.template /etc/ocs-intelligence/worker-a.env
cp infra/rig/worker-b.env.template /etc/ocs-intelligence/worker-b.env
# set WORKER_API_KEY in both; set Worker B's CUDA_VISIBLE_DEVICES to one GPU UUID
chmod 0600 /etc/ocs-intelligence/worker-*.env
cp infra/rig/ocs-llama-a.service infra/rig/ocs-llama-b.service /etc/systemd/system/
systemctl daemon-reload && systemctl enable ocs-llama-a ocs-llama-b
systemctl stop ollama        # frees all VRAM; check with nvidia-smi before starting workers
systemctl start ocs-llama-a ocs-llama-b
curl -H "Authorization: Bearer $WORKER_SECRET" http://127.0.0.1:8081/health
curl -H "Authorization: Bearer $WORKER_SECRET" http://127.0.0.1:8082/health
```

Worker A can take several minutes to load. Worker B's logs should show one visible CUDA device and all model layers offloaded. Confirm the running process uses only the chosen GPU in `nvidia-smi`. Set EC2's `GROUP_B_INFLIGHT` to Worker B's verified slot count.

For an existing Worker B, wait for its slots to go idle and back up its unit and env along with both routing env files. Start Bonsai on port 8082 and exercise it directly before changing the two aliases. Verify the public model list and completions, then remove the retired checkpoint.

## 5. Orchestrator

PyPI is DNS-blocked on the school network, so install the dependencies from Ubuntu and let the venv see them. Ubuntu 24.04 ships FastAPI 0.101.0, older than the `>=0.115` in `orchestrator/requirements.txt`, and it works. Don't `pip install -r` on the rig.

```bash
apt-get install -y python3-venv python3-fastapi python3-uvicorn python3-httpx
mkdir -p /opt/ocs-orchestrator /var/lib/ocs-orchestrator /etc/ocs-orchestrator
cp -r orchestrator /opt/ocs-orchestrator/
python3 -m venv --system-site-packages /opt/ocs-orchestrator/.venv
cp infra/rig/orchestrator.env.template /etc/ocs-orchestrator/orchestrator.env
# edit: WORKER_API_KEY (same secret as step 4) and PUBLIC_API_KEYS (include EC2’s RIG1_UPSTREAM_API_KEY)
chmod 0600 /etc/ocs-orchestrator/orchestrator.env
cp infra/rig/ocs-orchestrator.service /etc/systemd/system/
systemctl daemon-reload && systemctl enable --now ocs-orchestrator
```

## Check it worked

```bash
curl http://127.0.0.1:9000/healthz                  # {"status":"ok"}
curl http://127.0.0.1:9000/readyz                   # {"status":"ready"}
curl -H "Authorization: Bearer $RIG1_SERVICE_KEY" http://127.0.0.1:9000/v1/models
curl http://127.0.0.1:9000/v1/models                # 401 without a key
```

Then send one completion per model through `:9000`, and save the output and `timings` as a new file in [`evidence/`](../../evidence/evidence.md).

## If something goes wrong

| Symptom | Likely cause | Fix |
|---|---|---|
| `nvcc fatal : Unsupported gpu architecture 'compute_61'` | Building with CUDA 13 | Use `/usr/local/cuda-12.6/bin/nvcc` explicitly |
| Worker crash-loops, log shows `--metrics` parsed as a value | Bare `--flash-attn` | Use `--flash-attn on` |
| Worker fails with out-of-memory at start | Ollama still holds VRAM | `systemctl stop ollama`, check `nvidia-smi` |
| `pip` hangs | PyPI blocked | Use the Ubuntu packages above |
| `llama-server: error while loading shared libraries` | Build dir deleted | Rebuild. The binary needs `/opt/llama.cpp/src/build/bin`. |
