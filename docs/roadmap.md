# Roadmap

*Written 2026-12-29, 19:02 CST, and changed at 19:16 after the first experiments. The gains are estimates until an experiment replaces them.*

Each step has a reason to stop.

| Step | What we do | Possible gain | State, or reason to stop |
|---|---|---|---|
| 1 | [Change the smoothing setting](pass-marks.md#experiment-1-the-time-step-smoothing) | We hoped for 1.25 times | **Done, a miss.** 1.07 times at best |
| 2 | Run our [water solver](../solver/free_surface.py), the memory test and the profiler on a computer with an NVIDIA card | Shows the real speed of the card | **Ready to run.** Stop if the card is under 5 times faster than the same computer's processor |
| 3 | Extend the solver: three dimensions, a stream of water, a still hull, and thin slowed layers along it | 5 to 20 times, if it is accurate enough | Stop if it misses the ship's drag by more than 15% on three grids |
| 4 | Compile OpenFOAM v2612 for the card and run a dam break, then a ship hull | About 2 times, up to 3 if the water surface moves too | Stop if it cannot be compiled within a few sessions, or the whole run gains less than 1.5 times |
| 5 | Start each grid from the coarser grid's answer, and stop when the drag has settled | Unknown, perhaps 1.5 to 3 times | Stop if the settled drag depends on the starting point |
| 6 | Add a matrix-only graphics solver | At most 1.3 times on our runs | Only worth doing if a new profile shows pressure above half of the time |

Step 3 is the hard one. Our solver uses the same small cells everywhere, while OpenFOAM uses large cells far from the hull. The solver will need a mix of cell sizes, or many more cells, before it can compete on a hull.

## How this maps to the targets

| Target | Likely route |
|---|---|
| 2 times | Step 5 without a graphics card, or step 4 with one |
| 5 times | Steps 4 and 5 together, if both work. Gains overlap, so they cannot simply be multiplied |
| 10 to 20 times | Step 3 only, on a small built-in card. A large desktop card changes this |

## Our recommendations

- **First graphics-card run:** our own small water solver, because it exists, conserves water and needs only one free package.
- **OpenFOAM on the card:** version 2612 as released. If only the water-surface step is missing, we would port that step and offer it back to OpenFOAM.
- **Long term:** keep OpenFOAM on the processor as the reference. Use a lattice Boltzmann solver for quick comparisons of many shapes, then check the best few with OpenFOAM.
- **A full solver of our own:** decide after step 2. A fast card and a passed water-column test would justify step 3.

## Fewer simulations also save time

Screen many shapes with formulas and old tank tests, simulate a few on coarse grids, and refine only the best. Now and then, simulate a shape the quick methods rejected, to check that they are not throwing away good ones.

## For whoever runs step 2

Use a computer whose owner agrees, and leave its system, drivers and other programs as they are. The memory test needs under a minute and 1 GB of free memory. It installs nothing, and skips the graphics half if NVIDIA's `nvcc` compiler is missing.

```bash
bash tools/memory_speed/run.sh
```

For the solver, install NVIDIA Warp and NumPy (the Sea Duck project has [a script](https://github.com/Jthora/the_sea_duck_project/blob/main/compute/README.md)), then:

```bash
python solver/dam_break.py --width 32 64 96 128
```

Send back the printed lines and the kind of processor and card. Leave out computer names and anything else personal.
