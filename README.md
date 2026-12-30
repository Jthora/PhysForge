# PhysForge

**Make free flow-simulation software finish sooner on ordinary and graphics hardware, and prove that the answers stay the same.**

A simulation of water flowing past a hull can take hours or days. Much of that time goes on work that could be done faster, or skipped. PhysForge measures where the time goes, tries one change at a time, and records what each change gained and whether the drag still agrees.

It began as part of [the Sea Duck project](https://github.com/Jthora/the_sea_duck_project), which is engineering a real twin-engine amphibious aircraft and needs many hull simulations. Nothing here is specific to that aircraft.

## Where it stands

*29 December 2026. This is the first day.*

| Program | State |
|---|---|
| **A. OpenFOAM on any computer** | [Profiled](docs/bottlenecks.md) on a hull. Our first change to its code does one step at least 8 times faster in early checks. A full ship run gave the same drag within 0.02%. The whole run gained about 14% in short tests, which is still uncertain |
| **B. OpenFOAM on graphics cards** | [Source read](docs/openfoam-source-map.md). Most parts are ready in version 2612. Two that ships need are missing, and we plan to write them |
| **C. Our own solver for graphics cards** | [Runs a collapsing column of water](docs/pass-marks.md#experiment-2-a-column-of-water-collapses) within 7.3% of a 1952 experiment. One of its three pass marks is still missed |

**Nothing here has run on a graphics card yet.** All results so far come from a laptop processor. [Progress](docs/progress.md) shows what has been proved, and [the roadmap](docs/roadmap.md) says what comes next.

**Do you have an NVIDIA computer, large or small?** Start with [the handoff guide](docs/handoff.md).

## Try it

You need Python 3.8 or newer. The first tool also needs a running OpenFOAM simulation.

Find out what your computer can do, and test it. This installs nothing:

```bash
python3 tools/qualify.py
```

See where a running `interFoam` simulation spends its time:

```bash
python3 tools/profile_openfoam.py --seconds 25
```

Compare the memory speed of a computer's processor and its NVIDIA graphics card (under a minute, 1 GB of memory, installs nothing):

```bash
bash tools/memory_speed/run.sh
```

Try one changed setting on an OpenFOAM case, without touching the original:

```bash
python3 tools/compare_settings.py path/to/case --file system/fvSolution --entry PIMPLE/rDeltaTSmoothingCoeff --value 0.5
```

Build OpenFOAM's `interFoam` with the faster smoothing. This needs an installed OpenFOAM v2606 with its compiler tools:

```bash
cd openfoam/interFoamFast && wmake        # makes work/bin/interFoamFast
```

Run the water solver, after installing the free packages `warp-lang` and `numpy`. Add `--require-cuda` to stop if no card is used:

```bash
python solver/dam_break.py
```

Run every check that needs no graphics card, in about a minute:

```bash
bash tests/run_all.sh
```

## How we work

- The ordinary processor version stays as the reference and always works. Every speed-up is optional.
- A result includes the time for the whole program, the change in the answer, and the misses.
- When a program does not support something, we look at what it would take to add it.
- Nothing here needs paid software, a purchase or a system upgrade.

## Folders

| Folder | Contents |
|---|---|
| [docs](docs/) | Measurements, options, pass marks and roadmap |
| [tools](tools/) | Profiler, memory test and settings comparison |
| [openfoam](openfoam/) | Our changes to OpenFOAM |
| [solver](solver/) | Our own water solver and its first test |
| [experiments](experiments/) | Results as small JSON files |

## Licence

GPL-3.0-or-later for everything here, chosen on 2026-12-30. OpenFOAM uses the same licence, so changed solvers can be shared with it. The text is in [LICENSE](LICENSE).

PhysForge files no patents. New methods are published in enough detail to rebuild them, so that nobody can patent them later.
