# Progress: getting ready for graphics cards

*Updated 2026-12-29, 19:45 CST.*

**The tools for a first session are ready. None of them has run on a graphics card.**

Each line has the highest state that has been shown, not the state we hope for. The states, in order: Planned, Source implemented, CPU tested, CUDA compiled, CUDA executed, Numerically verified, Experimentally validated, Performance measured, Ready for routine use.

"CPU tested" means that it ran on an ordinary processor, or against a pretend computer. "CUDA compiled" means that LLVM's compiler built it for the card type `sm_87`. NVIDIA's own compiler has not been tried.

| Work | State | What exists | What is missing |
|---|---|---|---|
| **PF-J01** Discover the hardware | CPU tested | [qualify.py](../tools/qualify.py) asks the driver itself, so `nvidia-smi` is not needed | A run on a real card |
| **PF-J02** Native CUDA tests | CUDA compiled | [11 loops with known answers](../tools/cuda_check/check.cu), and automatic choice of card type | A run on a real card |
| **PF-J03** Separate ways to install | CPU tested | Four ways, each with its own obstacle. Warp builds for CUDA 11, 12 and 13 | Trying the installer on JetPack 5 and 6 |
| **PF-J04** Automation you can trust | CPU tested | No silent use of the processor, meaningful exit codes, private reports, a lock | A week of real scheduling |
| **PF-J05** Speed tests of flow loops | CUDA compiled | Matrix, gradient, limiter and smoothing loops, three kinds of memory, long runs | Numbers |
| **PF-J06** OpenFOAM's card version | Source implemented | [A 20-line trial loop](../tools/compiler_trial/loop.cpp) and [a source map](openfoam-source-map.md) | A compiler that works on a small ARM computer |
| **PF-J07** The missing OpenFOAM parts | CPU tested, smoothing only | [Ordered smoothing](pass-marks.md#experiment-3-the-same-smoothing-with-less-work). Drag changed by 0.02% in a full run | The water-surface limiter, and card versions of both |
| **PF-J08** Our water solver | CPU tested | Sums on the card, recorded steps, a processor-against-card check | A run on a card, three dimensions, and the missed 5% grid mark |
| **PF-J09** Living within limits | CPU tested | Limits on memory, load, heat and time. Saves and continues | A run on a computer that is really busy |
| **PF-J10** Sea Duck link | CPU tested | `--backend`, separate folders, code versions in results, `compare` | A full hull on both programs at equal load |
| **PF-J11** Tests without a card | CPU tested | [run_all.sh](../tests/run_all.sh): pretend JetPack 5 and 6 computers, missing driver, missing compiler | More pretend computers, from real reports |
| **PF-J12** One command | CPU tested | `qualify.py`, with private and shared reports | A run on a real card |
