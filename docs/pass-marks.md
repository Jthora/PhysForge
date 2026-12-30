# Pass marks for a faster simulation

*First written 2026-12-29, 19:00 CST, before any of these comparisons was run.*

A change counts as faster only if a whole simulation finishes sooner and gives the same answer. Each comparison uses the same computer, grid, starting point and stopping point.

| Check | Pass mark |
|---|---|
| Drag, averaged over the last quarter of the run | Within 1% of the unchanged run |
| Swing of the drag over that quarter | No more than 1.5 times the unchanged run |
| Water amount, in a closed tank | Constant to 0.1% |
| Water surface height, once we compare it | Within half a cell |
| Time | At least 15% less, measured by clock time for the whole program |
| Repeats | Three rounds, taking turns, with the middle value reported |

**These marks compare two versions of one simulation.** They do not show that either agrees with a real hull. That needs a towing-tank test, and each case keeps its own pass mark for it.

The clock time includes everything a user waits for: reading the case, copying data to a graphics card, solving and saving. A figure for one part, such as the pressure solver, is reported as that part only.

Loosening a solver's own error limit does not count as a speed-up. Misses are kept in [the experiments folder](../experiments/).

## Experiment 1: the time-step smoothing

**Question.** The hull runs spend about 20% of their time spreading the local time-step size smoothly between neighbouring cells. How much of that is needed?

**Change.** One number in `system/fvSolution`, `rDeltaTSmoothingCoeff`, from 0.05 to 0.1 (OpenFOAM's own default), 0.2, 0.5 and 1 (smoothing off).

**Why the answer should stay the same.** The method uses a different time step in each cell to reach the steady flow sooner. The steps shape the path, and should not matter once the flow is steady.

**What could go wrong.** Rough changes in the time step can make the run unstable, or slow its approach to the steady answer. A step that is quicker to calculate is then no gain.

**Plan.** Time all four values on the coarse ship hull (114,199 cells). Run the best one for the full 4,000 steps and apply the marks above. The unchanged run had not fully settled at that point, so if the drag differs by more than 1%, continue both before deciding.

**Result, 2026-12-29, 19:11 CST: a miss.** The best value, 0.1, took 7% less time for each step, and the mark is 15%. Values of 0.2 and above were slower, by 1.5 to 1.9 times. With rougher time steps the second pressure solve needed about 30 rounds instead of 4, which cost more than the smoothing had. Timings are in [smoothing-speed-dtc-coarse.json](../experiments/smoothing-speed-dtc-coarse.json). They cover the first 60 steps after the change, on a laptop that was also doing other work. The full-length accuracy run was not made, because no value earned it.

## Experiment 2: a column of water collapses

*Written 2026-12-29, 19:09 CST, before the solver's first run.*

**Question.** Does our small [graphics-card water solver](../solver/free_surface.py) move a water surface correctly?

**Compared with.** Martin and Moyce's 1952 experiment, Table 2, for a column 2.25 inches wide and twice as tall.

| Check | Pass mark |
|---|---|
| Time for the front to reach each of nine distances | Within 10% of the middle of the readings |
| Amount of water | Constant to 0.1% |
| Change between the two finest grids | No more than 5% |

**A pass would not show** that the solver can find a hull's drag. It has no moving stream, no hull and no towing-tank check yet.

**Result, 2026-12-29, 19:16 CST: a miss, on one of three marks.** The front stayed within 7.3% of the measurements on the finest grid, 96 cells across the column. The amount of water did not change. The two finest grids still differed by 5.9% at one distance, and the mark is 5%. The simulated slice is one cell thick, so splashes cannot break up sideways as real ones do. That is our guess at the cause. Numbers are in [water-column-processor.json](../experiments/water-column-processor.json).

## Experiment 3: the same smoothing with less work

*Written 2026-12-29, 19:17 CST, before the changed program's first run.*

**Question.** Can [a different order of work](../openfoam/interFoamFast/orderedSmooth.H) give the smoothing's answer sooner?

**Idea.** The smoothing spreads large values outwards, and OpenFOAM revisits cells as larger values arrive. Starting from the largest value and working down lets each cell pass its value on about once. The answer is the same, because the rule has only one solution.

| Check | Pass mark |
|---|---|
| Every smoothed value | Within 1% of OpenFOAM's, which ignores changes smaller than that |
| Drag after a full run | Within 1% of the unchanged run |
| Time for the whole run | At least 15% less |

**Result, 2026-12-29, 19:33 CST: the answers pass, the speed does not yet.**

| Check | Result |
|---|---|
| Every smoothed value | **Pass.** Never lower than OpenFOAM's, and at most 0.9% higher, over 25 steps |
| Drag after a full run | **Pass.** Changed by 0.02% after [4,000 steps](../experiments/ordered-smoothing-full-dtc-coarse.json) |
| Time | **Not passed yet.** About 14% less processor time for each step, in 8 timings against 4. The mark is 15% of clock time for a whole run |

The smoothing step itself fell from about 0.05 to 0.2 seconds down to about 0.005. In [the timing file](../experiments/ordered-smoothing-speed-dtc-coarse.json), "wave" is OpenFOAM's method. Both "unchanged" and "ordered" are the new one, because it is this program's default. Those two should be equal, and they differ by 8%, so the gain is uncertain by about that much.
