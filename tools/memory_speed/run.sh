#!/usr/bin/env bash
# Compares the memory speed of the processor and the graphics card. Takes under a minute and 1 GB of memory. Installs nothing.
#   bash tools/memory_speed/run.sh
set -euo pipefail
cd "$(dirname "$0")"; out="${TMPDIR:-/tmp}/memory_speed.$$"; mkdir -p "$out"; trap 'rm -rf "$out"' EXIT
cores=$(getconf _NPROCESSORS_ONLN)
cc -O3 -march=native -pthread cpu.c -o "$out/cpu"
for n in 1 $((cores / 2)) "$cores"; do "$out/cpu" "$n"; done
nvcc=$(command -v nvcc || ls /usr/local/cuda/bin/nvcc 2>/dev/null || true)
if [ -n "$nvcc" ]; then "$nvcc" -O3 gpu.cu -o "$out/gpu" && "$out/gpu"; else echo "Graphics card: skipped, because the CUDA compiler nvcc was not found"; fi
