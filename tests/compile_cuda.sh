#!/usr/bin/env bash
# Compiles our CUDA files to card instructions with clang, on a computer without CUDA. It cannot run them.
#   bash tests/compile_cuda.sh            CXX=clang++-18 to choose a clang. It needs LLVM's clang 16 or newer, not Apple's
# Exit code 3 means that no suitable clang was found.
cd "$(dirname "$0")/.."; out=$(mktemp -d); trap 'rm -rf "$out"' EXIT; bad=0
for c in "${CXX:-}" clang++-20 clang++-19 clang++-18 /opt/homebrew/opt/llvm@20/bin/clang++ /opt/homebrew/opt/llvm/bin/clang++ clang++; do
  [ -n "$c" ] && command -v "$c" >/dev/null && "$c" --print-targets 2>/dev/null | grep -q nvptx64 && { cxx=$c; break; }
done
[ -n "${cxx:-}" ] || { echo "Skipped: no clang here can write NVIDIA instructions"; exit 3; }
sdk=(); [ "$(uname -s)" = Darwin ] && sdk=(-isysroot "$(xcrun --show-sdk-path)")
for f in tools/cuda_check/check.cu tools/memory_speed/gpu.cu; do
  for side in device host; do
    arch=(); [ $side = device ] && arch=(--cuda-gpu-arch=sm_87)
    if "$cxx" -x cuda --cuda-$side-only "${arch[@]}" -nocudainc -nocudalib "${sdk[@]}" -Itests/stand_in_cuda -include cuda_runtime.h -O2 -std=c++17 -S "$f" -o "$out/x.s" 2>"$out/log"; then
      echo "compiles: $f, $side half$([ $side = device ] && echo ", $(grep -c '\.entry' "$out/x.s") kernels for sm_87")"
    else echo "FAILS: $f, $side half"; grep -E "error" "$out/log" | head -8; bad=1; fi
  done
done
exit $bad
