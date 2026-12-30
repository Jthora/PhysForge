# Handoff: running and developing PhysForge on an NVIDIA computer

*Written 2026-12-29, 19:45 CST. For the people and AI agents who look after a computer with an NVIDIA card. It is written with small ARM computers with a built-in card in mind, and also fits a desktop.*

**The job has two halves.** First prove what this computer can do, and run the queued simulations when it is idle. Then move OpenFOAM's missing parts to the card, one at a time, and compare each with the original.

**No part of PhysForge has run on a graphics card yet.** Your first session will be the first test. Expect something to fail, and report it.

The [rules for agents](../AGENTS.md) apply throughout.

## 1. First session

About 30 minutes, plus installation. PhysForge sits inside the Sea Duck project, which holds the simulation queue.

**Get the current version.** From the Sea Duck folder:

```bash
git pull && git submodule update --init
```

**Look, without testing anything.** This takes seconds and needs only Python 3.8:

```bash
python3 physforge/tools/qualify.py --look
```

It lists four separate ways to use the computer, and says what blocks each. One blocked way says nothing about the others.

| Way | What it needs | If it is blocked |
|---|---|---|
| Native CUDA | A working driver and `nvcc` | Look for `/usr/local/cuda/bin/nvcc`. On NVIDIA's ARM systems it belongs to the system's own CUDA package |
| Warp, for our water solver | A working driver | `bash compute/install_linux.sh gpu` picks the right version. It needs `uv`, not administrator rights |
| OpenFOAM on the processor | An installed OpenFOAM or Docker | `bash compute/install_linux.sh openfoam`. A person must agree, because it uses administrator rights |
| OpenFOAM on the card | `nvc++` or `acpp` | See task 3 below. Not needed for the first session |

**JetPack 5 and JetPack 6 both have a route, so neither needs an upgrade.** JetPack 5 has CUDA 11 and an older system library, so the installer picks Warp 1.8.1, whose published file lists only those as needs. On a Mac processor our solver gives the same answer with that version as with the newest. JetPack 6 gets the newest Warp.

**Test everything that can run:**

```bash
python3 physforge/tools/qualify.py --require-cuda --sustain 60
```

It needs about 2 GB of free memory, installs nothing, and writes a private report in `physforge/work/reports/`. It chooses the compiler target from the card itself, such as `sm_87` for compute capability 8.7.

**Then the simulation side:**

```bash
python3 compute/first_run.py
```

This repeats the tests above without `--require-cuda`, then runs a collapsing water column and a short ship trial in OpenFOAM.

### What to expect

| Test | A pass looks like | If not |
|---|---|---|
| Native CUDA | All 11 loops give the right answer, and `ran_on_card` is true | Read `builds` in the report. If a build fails for the card's own type, the tool tries `nvcc`'s default next |
| Same answer as the processor | Under 0.1% of cells differ | Keep the report. This is a real fault, and it comes before any speed work |
| Same answer with recorded steps | As above | Recorded steps have never been tested on a card. Use the solver without `--record` until this is fixed |
| 1952 experiment | Front within 10%, water steady, grids within 5% | **The last mark was missed on a processor (5.9%).** A miss there is expected and is not a card fault |
| Card in use | `card_busiest_percent` well above zero | On ARM systems `tegrastats` supplies this. Without it the field is empty, which is not a failure |

## 2. Daily running

Let a scheduler call this as often as it likes:

```bash
python3 compute/flow.py next --minutes 30 --keep-free 4 --max-load 0.7 --max-hours 12 --max-temp 85
```

Each call does one session on the next unfinished job, saves and exits. **These are processor runs.** They matter most to the Sea Duck today, and they give the reference answers that a card version must match.

| Setting | What it does |
|---|---|
| `--cores` | Set when a job is first built. The default is a quarter of the cores |
| `--keep-free 4` | Will not start unless 4 GB stays free. Saves and stops if free memory later falls below half of that |
| `--max-load 0.7` | Will not start if more than 70% of the processor is in use |
| `--max-temp 85` | Will not start above 75 °C. Saves and stops above 85 °C. Choose a value that suits the computer |
| `--max-hours 12` | Skips a job whose remaining time is longer than this |

| Exit code | Meaning | What to do |
|---|---|---|
| 0 | One session finished | Call again when convenient |
| 3 | Nothing left to do | Stop calling, and tell a person |
| 75 | Busy, or under 5 GB of disk free | Try again later |
| Anything else | A fault. If a job caused it, that job is marked `FAILED` | Read the message. Later calls skip that job |

**To stop at once,** send a normal stop signal (`kill`, never `kill -9`), or run `python3 compute/flow.py stop <job>`. It saves within a step or two. After a power cut, the next call continues from the last save.

**Only one simulation runs at a time** in a copy of the project. The lock frees itself if a program dies.

**The most useful results, in order:** `s40-hump-medium`, `s40-hump-full`, `dtc-medium`, `dtc-full`. The coarse S-40 hull missed its lift by 25%, and these runs show whether a finer grid fixes that. The coarse runs took 11 and 34 minutes on four laptop cores. The medium and full S-40 runs should take roughly 3 and 10 times as long as the coarse one, which is an estimate from cells and steps.

### Exit codes of the test tools

`qualify.py`, the CUDA check, `dam_break.py` and `gpu_speed.py` share these. Not every tool uses every code.

| Code | Meaning |
|---|---|
| 0 | Everything that ran passed. **Read the report for skipped tests** |
| 1 | A fault, such as a failed build |
| 2 | It ran, and an answer was wrong or missed its mark |
| 4 | No card was used, although one was required |
| 6 | Not enough memory |
| 75 | The computer is busy |

## 3. Next development tasks

Work from the top. Tasks 1 to 3 need the NVIDIA computer. Task 4 can be written and checked on any computer. Stop a task after about three working sessions without progress, write down why, and take the next one.

### Task 1. Record what this computer can do
Run the first session. Copy the shareable result with `--share`, read it, and update [progress.md](progress.md).
**Done when** every row for PF-J01 to PF-J03 has a measured state or a named obstacle.

### Task 2. Time the water solver on the card
```bash
output/compute/gpu-env/bin/python physforge/solver/dam_break.py --require-cuda --width 32 64 96 128 192
```
Repeat with `--record`, which replays recorded steps so that the processor sends fewer commands. Repeat with `--device cpu` for the comparison.
**Done when** three repeats of each agree within 10%, all with the same computer load, and the table gives seconds for the whole run.
**Then** find the largest remaining cost, and extend the solver to three dimensions.

### Task 3. Find a compiler for OpenFOAM's card version
Start with the [20-line loop](../tools/compiler_trial/loop.cpp). `qualify.py` tries it with every compiler it finds.

| Step | How | Go on if |
|---|---|---|
| a. NVIDIA's `nvc++` | Unpack the free HPC SDK into a private folder. Check its CUDA and system needs first. NVIDIA supports only server ARM chips, but [one owner got it working](https://forums.developer.nvidia.com/t/154204) with a 2020 version | The loop says `RIGHT` **and** the card was busy |
| b. AdaptiveCpp's `acpp` | Build it in a private folder with an LLVM that it supports | Same |
| c. `nvcc` | Write CUDA versions of `for_each_n` and `transform_n` for the few loops that matter. OpenFOAM has a rule for `.cu` files | a and b both failed |
| d. OpenFOAM's core library | Copy the rule folder `linuxARM64Nvidia-gpu` in v2612, change `cc90` to the card's type and `mem:unified` to `mem:managed`. For AdaptiveCpp, make an ARM copy of `linux64Acpp` without `-m64` | The library builds, and a small field sum is right |
| e. `interFoam` | Dam break, then the coarse ship | The answers match the processor within 1% |

A right answer alone does not prove that the card did the work, because these compilers can fall back to the processor. Check the card's load too.

Record each failure with the command, compiler version, first error, and its kind: missing tool, unsupported system, compiler fault, missing library, memory model, or our own code. Steps d and e need about 10 GB of disk.
**Done when** one route runs the dam break on the card, or all three have a written obstacle.

### Task 4. Move the two missing routines
The [source map](openfoam-source-map.md) names the files, the pattern to copy and the checks.

1. **Water-surface limiter** (`MULESTemplates.C`, then `CMULESTemplates.C`). Turn "faces add to cells" into "cells collect from their faces". Keep the old function beside it, and compare each face's limit to 10 digits on a processor.
2. **Time-step smoothing.** Our [ordered version](../openfoam/interFoamFast/orderedSmooth.H) already works in bands. Turn each band into one loop, and check it with `smoothMethod compare`.

**Done when** each passes on a processor, then on a card. Speed comes last.

### Task 5. Keep the data on the card
Profile the whole program again. Find what still runs on the processor or waits for memory, join loops that read the same data, and repeat. A fast routine gains little if its data has to come back.

## 4. Compare the two programs fairly

Build [our changed solver](../README.md#try-it) first. It was written for OpenFOAM v2606. **Nobody has tried it with other versions.** Then:

```bash
python3 compute/flow.py run dtc-coarse
python3 compute/flow.py run dtc-coarse --backend fast
python3 compute/flow.py compare dtc-coarse
```

The two keep separate folders and record which version of the code they used. `compare` fails if the drag, lift or moment differs by more than 1%. The speeds count only if both runs used the same cores and the computer was equally busy.

`--backend fast` is also a processor program today. A card version will get its own name.

## 5. Send results back

1. Add `--share` to `qualify.py`, `first_run.py` or `flow.py report`. Shared copies go in `physforge/experiments/computers/` or `compute/results/`.
2. **Read the file before committing it.** The tools leave out names, addresses and home folders. Check anyway.
3. Commit on a branch, with misses and faults included. Commit PhysForge first, then the Sea Duck project, which records the PhysForge version.
4. Update [progress.md](progress.md) and the result under its pass mark.

**Ask a person before:** using administrator rights, downloading more than about 1 GB, raising a limit in section 2, starting a job over 12 hours, changing a pass mark, or offering code to another project.
