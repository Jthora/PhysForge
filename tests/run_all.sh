#!/usr/bin/env bash
# Every check that needs no graphics card and no GitHub service. About a minute. Exit code 1 if anything fails.
#   bash tests/run_all.sh [a Python that has Warp and NumPy]
cd "$(dirname "$0")/.." || exit 1
bad=0; say() { printf '%-46s %s\n' "$1" "$2"; }
try() { local name=$1; shift; local out; out=$("$@" 2>&1); local c=$?
  case $c in 0) say "$name" passed;; 3) say "$name" "skipped: a tool is missing";; *) say "$name" "FAILED (code $c)"; echo "$out" | tail -15; bad=1;; esac; }
for f in tools/*.py solver/*.py; do try "$f can be read" python3 -c "import ast,sys; ast.parse(open('$f').read())"; done
for f in tools/*/*.sh tests/*.sh; do try "$f can be read" bash -n "$f"; done
try "pretend computers" python3 -m unittest discover tests
try "CUDA programs compile" bash tests/compile_cuda.sh
W=${1:-work/gpu-env/bin/python}
if [ -x "$W" ]; then try "water solver, same answer twice" "$W" solver/dam_break.py --same-as-processor --device cpu; else say "water solver" "skipped: no Python with Warp"; fi
[ $bad = 0 ] && echo "All good" || echo "Something failed"; exit $bad
