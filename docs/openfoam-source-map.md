# OpenFOAM v2612 on graphics cards: what the source shows

*Read 2026-12-29, 19:12 to 19:20 CST, from the public tag `OpenFOAM-v2612` and the branches `feature-gpu` and `develop`. We read this version's code and have not compiled it.*

**OpenFOAM already has most of what our hull run needs on a graphics card, including build settings for ARM computers with an NVIDIA card. Two routines are missing, and they take about 41% of our run.** Neither development branch has them yet, so writing them would be useful to everyone who simulates ships.

This corrects our [first comparison](gpu-options.md), which went by the release notes. Those do not mention the ARM settings.

## How it works

Loops go through one file, `src/OpenFOAM/containers/Lists/policy/ListPolicy.H`. Its functions `for_each_n` and `transform_n` send a loop to the card when it has 1,000 items or more, and otherwise run it on the processor. 38 source files call them. The setting is chosen when OpenFOAM is compiled (`FOAM_OFFLOAD`).

A loop over faces that adds to cells would have two threads writing to one place. OpenFOAM turns it around: each cell collects from its own faces, using `cellReduceFunctor` and the lists `ownerStartAddr`, `losortStartAddr` and `losortAddr`. `fvcSurfaceIntegrate.C` is the clearest example to copy.

## What our hull run uses

Shares are from [our profile](bottlenecks.md). "Ready" means that the source has a card version. It does not mean that anyone has measured it on this case.

| Part | Share | State in v2612 | Where |
|---|---|---|---|
| Field arithmetic, gradients, matrix building | about 21% | Mostly ready | `FieldFunctions.C`, `gaussGrad.C`, `cellLimitedGrad.C`, `fvMatrix.C`, `LimitedScheme.C`, `linearUpwind.C` |
| Pressure | about 22% | Ready for `GAMG` with the `twoStageGaussSeidel` smoother. Our case chooses `DIC`, so its settings must change | `GAMGSolver*.C`, `twoStageGaussSeidelSmoother.C` |
| Water surface | about 21% | **Missing.** No card loops in the limiter | `MULESTemplates.C`, `CMULESTemplates.C` |
| Time-step smoothing | about 20% | **Missing**, and the method itself resists a card | `fvcSmooth.C`, `FaceCellWave.C` |
| Turbulence | about 14% | Mostly field arithmetic, so mostly ready. The `omega` wall function has a card version. Our case's `symGaussSeidel` has none | `kOmegaSSTBase.C`, `omegaWallFunction*.C` |
| Exchange between processors, `syncTools` | inside the others | No card loops. One card with one process avoids most of it | `syncToolsTemplates.C` |

## Why it may not run yet, by kind of obstacle

| Obstacle | Kind | Way through |
|---|---|---|
| The rule `linuxARM64Nvidia-gpu` targets `cc90`, NVIDIA's large ARM servers | Build setting | Copy the rule and change the target to the small computer's type |
| It asks for `mem:unified`. Small ARM computers share memory in a different way | Hardware and compiler | Try `mem:managed` first. This is the least certain step |
| NVIDIA says its HPC compiler supports only server ARM chips. One owner still [got it working on a small one](https://forums.developer.nvidia.com/t/using-nvc-s-stdpar-on-jetson-xavier-nx/154204) with a 2020 version | Compiler support | Test one 20-line loop before trying OpenFOAM |
| The open compiler AdaptiveCpp has a rule for Intel and AMD computers only (`linux64Acpp`) | Build setting | Make `linuxARM64Acpp`. The visible differences are `-m64` and the name |
| Neither compiler works | Compiler support | Write a CUDA version of `for_each_n` and `transform_n`, compiled with `nvcc`, for the few loops that matter. OpenFOAM has a rule for `.cu` files |
| The limiter and the smoothing | Missing code | Below |

## Change 1: smoothing in a better order

| | |
|---|---|
| **Now** | `fvc::smooth` starts a `FaceCellWave` from every steep face at once. Cells are raised again and again, and all processors stop to compare notes after every layer |
| **Its job** | Raise each cell to at least its neighbour's value divided by 1.05, so that the local time step changes gently |
| **Measured cost** | 19 to 20% of the run, a third of it waiting |
| **Change** | [Largest values first](../openfoam/interFoamFast/orderedSmooth.H), in bands. Each cell passes its value on about once |
| **Needs** | Nothing new. Runs on the processor today |
| **Difficulty** | Low. About 80 lines, written |
| **Expected gain** | Up to 1.2 times on the processor. [Result](pass-marks.md#experiment-3-the-same-smoothing-with-less-work) |
| **Risk to the answer** | Very low. There is one right answer, and we compare against OpenFOAM's |
| **Check** | Every cell within 1% of OpenFOAM's, then the drag of a full run |
| **Offer to OpenFOAM** | Strong. It helps every steady ship run, with or without a card |
| **Undo** | One setting, `smoothMethod wave` |
| **Next** | Do each band as one card loop. Cells in a band do not depend on each other |

## Change 2: the water-surface limiter

| | |
|---|---|
| **Now** | `MULES::limiterCorr` and `MULES::limiter` hold plain loops. Three kinds appear: faces adding to cells, cells alone, and faces alone |
| **Its job** | Move water between cells without any cell becoming more than full or less than empty |
| **Measured cost** | Up to 21% of the run, together with the surface curvature |
| **Change** | Faces adding to cells become cells collecting from faces, copied from `fvcSurfaceIntegrate.C`. The other loops go straight into `for_each_n`. The two sums made on each pass can share one loop, which halves their memory traffic |
| **Needs** | `ListPolicy.H` from v2612. The loops can be written and checked on a processor |
| **Difficulty** | Medium. About 400 lines in two files, plus edge cases at the boundaries |
| **Expected gain** | None alone. It raises the limit for a card from about 2.4 times to well above that, because it removes the largest missing piece |
| **Risk to the answer** | Low. Sums are added in another order, so tiny rounding differences are expected |
| **Check** | Run old and new on the same step and compare each face's limit to 10 digits. Then the dam break and the water amount |
| **Offer to OpenFOAM** | Strong. Every water-surface solver uses it |
| **Undo** | Keep the old function beside it |

## Change 3: build it for a small ARM computer

| | |
|---|---|
| **Now** | A rule for large ARM servers, and an open-compiler rule for Intel and AMD |
| **Change** | Two new rule folders, tried on a 20-line loop, then the core library, then a dam break |
| **Needs** | Access to such a computer, about 10 GB of disk, and free compilers |
| **Difficulty** | Unknown until the 20-line test |
| **Expected gain** | About 2 to 3 times for ported parts, from memory speed. Joining loops together could beat that, because it cuts the memory traffic |
| **Check** | The dam break first, then the coarse ship hull against the processor version |
| **Offer to OpenFOAM** | Good, if the rules are small and someone can maintain them |
| **Undo** | Separate folders. The normal build is untouched |

## Keeping the data on the card

Moving one routine gains little if its data must come back. Once changes 1 and 2 are in place, every large loop in a time step could stay on the card, except exchanges between processors, some boundary conditions and saving to disk. On computers where both processors share the same memory, nothing needs copying, but caches still have to be kept in step. We need a measurement before planning more here.
