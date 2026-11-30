#!/usr/bin/env bash
# Prepare Worker B's checkpoint and runtime without restarting services.
set -euo pipefail

runtime=/opt/llama.cpp-prism
cuda=/usr/local/cuda-12.6
tag=prism-b12128-d7b2896
commit=d7b28968306207fd176e7ff10796ccb6be607865
models=/srv/ocs-intelligence/models
repo=prism-ml/Ternary-Bonsai-2.5-27B-GGUF
file=Ternary-Bonsai-2.5-27B-PTQ1_0-mtp.gguf
size=6232818944
sha256=e0fc5f3d47b9c926d52677d303b19df356a2376614b3e1cb9973865fc04ca431

check_checkpoint() {
  printf '%s  %s\n' "$sha256" "$1" | sha256sum --check
}

download_checkpoint() {
  local target="$models/$file"
  local staging="$models/.bonsai-download"
  local downloaded="$staging/$file"

  if [[ -e $target ]]; then
    check_checkpoint "$target"
    return
  fi

  install -d -m 0755 "$staging"
  if [[ ! -f $downloaded ]]; then
    if ! command -v hf >/dev/null ||
        ! hf download "$repo" "$file" --local-dir "$staging"; then
      downloaded="$downloaded.part"
      if [[ $(stat -c %s "$downloaded" 2>/dev/null || true) != "$size" ]]; then
        curl --fail --location --retry 5 --retry-delay 5 --connect-timeout 15 \
          --continue-at - --output "$downloaded" \
          "https://huggingface.co/$repo/resolve/main/$file"
      fi
    fi
  fi
  check_checkpoint "$downloaded"
  chmod 0644 "$downloaded"
  mv -T -- "$downloaded" "$target"
}

build_runtime() {
  if [[ ! -d $runtime ]]; then
    git clone --depth 1 --branch "$tag" https://github.com/PrismML-Eng/llama.cpp.git "$runtime"
  fi
  if [[ $(git -C "$runtime" rev-parse HEAD) != "$commit" ]]; then
    echo "Unexpected source revision in $runtime" >&2
    return 1
  fi
  cmake -S "$runtime" -B "$runtime/build" \
    -DGGML_CUDA=ON -DGGML_CUDA_NCCL=OFF -DCMAKE_CUDA_ARCHITECTURES=61 \
    -DCMAKE_CUDA_COMPILER="$cuda/bin/nvcc" -DCUDAToolkit_ROOT="$cuda" \
    -DCMAKE_BUILD_TYPE=Release -DLLAMA_BUILD_UI=OFF -DLLAMA_USE_PREBUILT_UI=OFF
  nice cmake --build "$runtime/build" --target llama-server --parallel 2
  "$runtime/build/bin/llama-server" --version
}

case "${1:-}" in
  model) download_checkpoint ;;
  runtime) build_runtime ;;
  *) echo "Usage: bash $0 {model|runtime}" >&2; exit 2 ;;
esac
