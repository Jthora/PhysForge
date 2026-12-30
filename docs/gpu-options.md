# Which graphics-card software could help?

*Checked 2026-12-29, 18:10 to 19:02 CST, by one AI agent reading each project's own files and papers. Nothing on this page has been run here. OpenFOAM's row was corrected at 19:20 CST from its source.*

**No free program we found is shown to speed up this kind of hull simulation on a graphics card.** That covers OpenFOAM's water-and-air solver on a still hull with a published towing-tank comparison. Several come close, and each lacks a different piece. The commercial program STAR-CCM+ says it does this job on a graphics card, so the physics allows it.

## Two limits to know first

**How much of the work moves.** Pressure solving is [about 22% of our run](bottlenecks.md). Any add-on that only solves matrices can make the whole run at most about 1.3 times faster.

**How fast the memory is.** These simulations mostly wait for memory. On one small ARM computer with a built-in NVIDIA card, owners measured about [55 GB/s for the processor](https://forums.developer.nvidia.com/t/331766) and 152 GB/s for the card. Moving the same loops there unchanged could therefore gain about 3 times. That ratio is our estimate, and `tools/memory_speed/run.sh` tests it. It is a limit for a direct copy. Joining loops so that they read memory fewer times can beat it. A desktop or data-centre card has far faster memory of its own, so published gains from those do not carry over.

Going well beyond 3 times on such a computer means changing the program so that it touches less memory for each answer.

## Add-ons that solve matrices only

All share the 1.3 times limit for our case.

| Project | Licence | Fits | What we found |
|---|---|---|---|
| [NVIDIA AmgX](https://github.com/NVIDIA/AmgX) | BSD 3-clause | The library behind the next two | Version 2.5.0, December 2025. We found no ARM test results |
| [openfoam-amgx](https://github.com/tasdingchen-alt/openfoam-amgx) | GPL 3.0 or later | OpenFOAM Foundation version 12, a different branch from ours | Its own test on 2 million cells and a laptop graphics card: 7 to 10% faster than OpenFOAM's solver at best, and slower with default settings |
| [AmgX4Foam](https://github.com/PavlovEgor/AmgX4Foam) | **None stated**, so it cannot be reused | OpenFOAM v2512, CUDA 13.1 | Switched on from a case file. The related [CINECA code](https://gitlab.hpc.cineca.it/exafoam/foamExternalSolvers) should be checked before asking its author for a licence |
| [OGL](https://github.com/hpsim/OGL) with [Ginkgo](https://github.com/ginkgo-project/ginkgo) | GPL 3.0 or later, BSD 3-clause | OpenFOAM v2106 or newer | The best licensed fit for our version. Its multigrid solver is marked experimental |
| PETSc, cuSPARSE, Kokkos | Not checked | Building blocks | Same limit when used for matrices, so we stopped there |

## Moving most of OpenFOAM

| Project | Fits | What we found |
|---|---|---|
| [OpenFOAM v2612](https://www.openfoam.com/news/main-news/openfoam-v2612/infrastructure), December 2026 | Ours is v2606 | Moves field arithmetic, most equation building and pressure solving. The [source](openfoam-source-map.md) has build settings for large ARM servers with an NVIDIA card and for the open compiler AdaptiveCpp, but no card version of the water-surface step. NVIDIA's own compiler [lists](https://docs.nvidia.com/hpc-sdk/hpc-sdk-release-notes/index.html) only server-class ARM processors |
| [SPUMA](https://arxiv.org/html/2512.22215v1) | v2412, one solver for a single fluid | One data-centre card matched about 200 to 300 processor cores with over 10 million cells. Water and air together are "currently not supported" |
| [RapidCFD](https://github.com/SimFlowCFD/RapidCFD-dev) | An old OpenFOAM with an old CUDA | Useful to read, too old to adopt |

The release that moves the most is the one most likely to help, and the missing water-surface step is about 21% of our run. If that and the smoothing stay on the processor, the limit is about 2.4 times.

## Programs made for graphics cards

| Project | Licence | Water surface | What is missing for us |
|---|---|---|---|
| [DualSPHysics](https://github.com/DualSPHysics/DualSPHysics) | LGPL 2.1 | Yes, water as particles | Its set-up tools exist only for Intel and AMD processors. Good for splashes. We judge that steady drag suits the method less well, without having tested it |
| [kynema-sgf](https://github.com/Kynema/kynema-sgf), formerly AMR-Wind | BSD 3-clause | Yes, same family of method as ours | We found no example with a detailed ship hull |
| [Warp](https://github.com/NVIDIA/warp) | Apache 2.0 | No, a toolkit | Everything. It is how we would write our own |
| [FluidX3D](https://github.com/ProjectPhysX/FluidX3D) | Forbids commercial and military use | Yes | A licence that fits an aircraft project |
| STAR-CCM+ 2602 | Commercial | Yes | It costs money. Its maker reports that [one card matched about 250 processor cores](https://blogs.sw.siemens.com/simcenter/simcenter-star-ccm-2602-released/) on a sloshing tank, not a hull |

Lattice Boltzmann, a method that passes simple numbers between neighbouring boxes, suits graphics cards best. We found no free version with a published towing-tank drag check. That is the clearest gap for new work.

## Things we are assuming without proof

- The memory figures come from forum posts, and NVIDIA says its own memory sample is not a reliable benchmark.
- v2612 can be compiled for a small ARM computer. An open compiler, [AdaptiveCpp](https://github.com/AdaptiveCpp/AdaptiveCpp), might replace NVIDIA's. OpenFOAM has a rule for it on Intel and AMD computers, and we have seen no results.
- The shares of time measured on a laptop with 265,510 cells hold for larger grids.
- A lattice Boltzmann program could reach drag errors near our present ones at the hull's scale. Thin layers of slowed water along the hull are the hard part.
- None of the licences has been read by a lawyer.
