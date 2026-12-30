# Roadmap

*Written 2026-12-29, 19:02 CST. The gains are estimates until an experiment replaces them.*

Each step has a question, a pass mark and a reason to stop. The cheapest comes first.

| Step | What we do | Possible gain | Stop if |
|---|---|---|---|
| 1 | [Change the smoothing setting](pass-marks.md#experiment-1-the-time-step-smoothing) | Up to 1.25 times | Drag moves by more than 1%, or the run becomes unstable |
| 2 | Start each grid from the coarser grid's answer, and stop when the drag has settled | Unknown, perhaps 1.5 to 3 times | The settled drag depends on the starting point |
| 3 | Run the memory test and the profiler on a computer with an NVIDIA card | None. It sets the limit for steps 4 and 5 | The card's memory is under 2 times faster |
| 4 | Compile OpenFOAM v2612 for the card and run a dam break, then a ship hull | About 2 times, up to 3 if the water surface moves too | It cannot be compiled within a few sessions, or the whole run gains less than 1.5 times |
| 5 | Write a small water-surface solver with Warp, using the lattice Boltzmann method. Dam break first, then a towed hull | 5 to 20 times, if it is accurate enough | It misses the dam break, or misses the ship's drag by more than 15% on three grids |
| 6 | Add a matrix-only graphics solver | At most 1.3 times on our runs | Only worth doing if a new profile shows pressure above half of the time |

Steps 1 and 2 need only a laptop. Step 5 can be written and tested on a laptop processor and timed on a card later.

## How this maps to the targets

| Target | Likely route |
|---|---|
| 2 times | Steps 1 and 2 together, with no graphics card |
| 5 times | Steps 1, 2 and 4 together, if all three work. Gains overlap, so they cannot simply be multiplied |
| 10 to 20 times | Step 5 only, on a small built-in card. A large desktop card changes this |

## Our recommendations

- **Smallest useful change now:** the smoothing setting, because it needs no new software.
- **First graphics-card attempt:** OpenFOAM v2612 as released. If only the water-surface step is missing, we would port that step and offer it back to OpenFOAM.
- **Long term:** keep OpenFOAM on the processor as the reference. Use a lattice Boltzmann solver for quick comparisons of many shapes, then check the best few with OpenFOAM.
- **A solver of our own:** not yet. It becomes worthwhile if step 3 shows fast memory and step 4 stops early. The dam break is the first gate.

## Fewer simulations also save time

Screen many shapes with formulas and old tank tests, simulate a few on coarse grids, and refine only the best. Now and then, simulate a shape the quick methods rejected, to check that they are not throwing away good ones.

## For whoever runs step 3

Use a computer whose owner agrees, and leave its system, drivers and other programs as they are. The memory test needs under a minute and 1 GB of free memory. It installs nothing, and skips the graphics half if NVIDIA's `nvcc` compiler is missing.

```bash
bash tools/memory_speed/run.sh
```

Send back the printed lines and the kind of processor and card. Leave out computer names and anything else personal.
