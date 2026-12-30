# PhysForge

**Make free flow-simulation software finish sooner on ordinary and graphics hardware, and prove that the answers stay the same.**

A simulation of water flowing past a hull can take hours or days. Much of that time goes on work that could be done faster, or skipped. PhysForge measures where the time goes, tries one change at a time, and records what each change gained and whether the drag still agrees.

It began as part of [the Sea Duck project](https://github.com/Jthora/the_sea_duck_project), which is engineering a real twin-engine amphibious aircraft and needs many hull simulations. Nothing here is specific to that aircraft.

## Where it stands

*29 December 2026. This is the first day.*

| Part | State |
|---|---|
| Where OpenFOAM's time goes on a hull | [Measured](docs/bottlenecks.md) on a laptop |
| Which graphics-card projects could help | [Compared](docs/gpu-options.md) from their own documents. None has been run here yet |
| First speed-up, a change to one setting | [Pass marks set](docs/pass-marks.md), experiment next |
| Processor and graphics memory test | Processor half works. The graphics half has never been compiled |
| A solver of our own | Not started. [The roadmap](docs/roadmap.md) says what would justify one |

**PhysForge has not made anything run on a graphics card yet.**

## Try it

You need Python 3.8 or newer. The first tool also needs a running OpenFOAM simulation.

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

## How we work

- The ordinary processor version stays as the reference and always works. Every speed-up is optional.
- A result includes the time for the whole program, the change in the answer, and the misses.
- Smallest change first. A new solver comes last, if at all.
- Nothing here needs paid software, a purchase or a system upgrade.

## Folders

| Folder | Contents |
|---|---|
| [docs](docs/) | Measurements, options, pass marks and roadmap |
| [tools](tools/) | The three programs above |
| [experiments](experiments/) | Results as small JSON files |

## Licence

Not chosen yet, so for now the usual copyright rules apply. The suggestion is Apache 2.0 for our own tools and GPL 3.0 or later for anything built into OpenFOAM, which uses that licence.
