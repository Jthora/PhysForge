# Where the time goes

*Measured 2026-12-29, 18:50 to 18:59 CST.*

**No single part takes more than a quarter of the time.** A graphics-card add-on that only solves the pressure equations could therefore make this simulation at most about 1.3 times faster, even if the card took no time at all.

## The measurement

The case is OpenFOAM v2606's `interFoam` solving water and air around the S-40 flying-boat hull on 265,510 cells, split between four laptop processor cores. We looked at each process about every 5 milliseconds and noted which routine was busy, twice, several minutes apart.

| Part of the work | First look | Second look | Of which waiting for other cores | Limit if it became instant |
|---|---|---|---|---|
| Pressure, including set-up | 23.0% | 21.7% | 4.5% | 1.3 times |
| Water surface | 21.4% | 21.9% | 3.3% | 1.3 times |
| Building equations and field arithmetic | 21.1% | 21.6% | 2.6% | 1.3 times |
| Smoothing the time-step size | 19.8% | 19.4% | 6.1% | 1.25 times |
| Turbulence | 13.3% | 13.9% | 2.3% | 1.2 times |
| Other matrix solving | 1.6% | 1.6% | 0.4% | 1.0 times |

The looks took 17,380 and 13,916 samples. The second is saved in [profile-s40-coarse.json](../experiments/profile-s40-coarse.json). A short memory test ran during part of it.

The limit comes from Amdahl's law: if a part takes a share *p* of the time, removing it makes the whole 1 / (1 − *p*) times faster.

## What it tells us

**The pressure solver has little left to do.** Each step solves for pressure twice, and each solve needs about 3.7 rounds. The method steps gently towards a steady flow, so the last answer is already a good guess. Pressure takes a larger share in runs that follow time closely, so those need their own profile.

**The smoothing earns its time.** We tried [less of it](pass-marks.md#experiment-1-the-time-step-smoothing). OpenFOAM's usual value, 0.1 instead of this case's 0.05, saved 7%. Anything rougher made the pressure so much harder to solve that the run slowed down.

**A large gain needs everything moved together.** To run twice as fast through a graphics card, at least half of the work must move there, and the data must stay there between parts.

## What it does not tell us

It is one case, on one laptop, at one grid size. Larger grids and more cores will shift the shares. To repeat it on another computer, start a simulation and run `python3 tools/profile_openfoam.py`. The Linux half of that tool has not been tried.
