# Roadmap

*First written 2026-12-29, 19:02 CST. Rewritten at 19:20 CST, after the first experiments and a reading of OpenFOAM's source. Gains are estimates until an experiment replaces them.*

PhysForge improves simulation software. When a program does not support some hardware, we ask what it would take to add that support. All the programs we use are open, and we may change them.

Three programs run side by side. None replaces another.

## A. Make OpenFOAM faster on any computer

| Step | State |
|---|---|
| Profile a hull run | [Done](bottlenecks.md) |
| Loosen the smoothing setting | [Done, a miss](pass-marks.md#experiment-1-the-time-step-smoothing). 1.07 times at best |
| Do the smoothing in a better order | [Written, being tested](pass-marks.md#experiment-3-the-same-smoothing-with-less-work) |
| Start each grid from the coarser grid's answer, and stop when the drag has settled | Next |
| Swap our case's smoothers for ones that also work on a card, and measure the cost | After that |

## B. Put OpenFOAM on graphics cards

The [source map](openfoam-source-map.md) names the files, the obstacles and the checks.

| Step | Needs a graphics card? | State |
|---|---|---|
| Rewrite the water-surface limiter with OpenFOAM's own card loops, and check it on a processor | No | Next |
| Do the smoothing one band at a time as card loops | No, except to time it | After the limiter |
| Compile a 20-line loop on a small ARM computer, with NVIDIA's compiler and with AdaptiveCpp | Yes | Ready to prepare |
| Build v2612 there, and run the dam break and the coarse ship | Yes | After the 20-line loop |
| Profile again, and join loops that read the same data | Yes | After that |
| Offer finished pieces to OpenFOAM | No | A maintainer decides when |

## C. Our own solver for graphics cards

| Step | State |
|---|---|
| [Water solver](../solver/free_surface.py) against a [1952 experiment](pass-marks.md#experiment-2-a-column-of-water-collapses) | Runs. Close to the measurements, but not yet a pass |
| Time it on an NVIDIA card | Ready to run |
| Three dimensions, a stream of water and a still hull | After the timing |
| Large cells far from the hull, and thin slowed layers along it | The hard part |
| Compare with the ship hull in a towing tank, on three grids | The test that counts |

## Work limits, and what happens at each one

Each approach gets a limit so that effort stays in proportion. Reaching a limit starts a review. It does not end the goal.

| If this happens | Then |
|---|---|
| A build fails after about three working sessions | Write down exactly why, then try the next compiler route in the source map |
| A card version gains under 1.5 times | Profile it, find what is still on the processor or waiting for memory, and move or join that |
| Memory speed is the limit | Cut the traffic: join loops, drop temporary fields, use smaller numbers where a check allows |
| A method does not suit a card | Look for another method with the same answer, as we did for the smoothing |
| Two reviews in a row find no better idea | Pause that approach, publish what we learned, and move the effort to another program |

## Targets

| Whole run, compared with today | Likely route |
|---|---|
| 1.2 times | The new smoothing order, on any computer |
| 2 to 3 times | Program A's remaining steps, or program B on a small built-in card |
| 5 times | Programs A and B together, with joined loops |
| 10 to 20 times | Program C, or program B on a large desktop card |

Gains overlap, so they cannot simply be multiplied.

## Three separate scores

A result always says which of these it is about.

- **Numbers:** does the changed program give the same answer as the original?
- **Physics:** does the simulation agree with a real experiment?
- **Speed:** how long does the whole run take?

A faster program can pass the first and third while the simulation still misses the experiment. That is the case for one hull in the Sea Duck project, whose lift is 25% too low on a coarse grid.

## Running it on an NVIDIA computer

Use a computer whose owner agrees, and leave its system, drivers and other programs as they are. The memory test takes under a minute, needs 1 GB of free memory and installs nothing.

```bash
bash tools/memory_speed/run.sh
```

For the solver, install NVIDIA Warp and NumPy ([one way to do it](https://github.com/Jthora/the_sea_duck_project/blob/main/compute/README.md)), then:

```bash
python solver/dam_break.py --width 32 64 96 128
```

Send back the printed lines and the kind of processor and card. Leave out computer names and anything else personal.
