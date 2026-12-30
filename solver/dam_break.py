#!/usr/bin/env python3
"""First test of the water-surface solver: a column of water collapses, and the front is timed against a 1952 experiment.

    python solver/dam_break.py                      two grids; minutes on a processor, seconds on a graphics card
    python solver/dam_break.py --width 16           one coarse grid, for a quick look

Measured: J. C. Martin and W. J. Moyce, Phil. Trans. Royal Society A 244 (1952), Table 2: a column 2.25 inches wide and twice
as tall. Z is how far the front has run, in column widths. T is time times sqrt(2 g / width). They could not time the release
exactly, so they set T = 1.19 at Z = 1.44 for every run, and we shift our clock the same way.
"""
import argparse, json, math, pathlib, sys, time
import numpy as np
import warp as wp
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); from free_surface import Tank

# Z: slowest and fastest reading of T for the 2.25-inch column (read from a scan)
MEASURED = {1.89: (1.61, 1.67), 2.33: (1.99, 2.02), 2.78: (2.35, 2.39), 3.22: (2.62, 2.74), 3.67: (2.93, 3.08), 4.11: (3.21, 3.46), 5.0: (4.06, 4.09), 5.89: (4.45, 4.50), 7.0: (5.11, 5.16)}
LIMITS = dict(front_percent=10, water_percent=.1, between_grids_percent=5)
WIDTH, GRAVITY, NU = 2.25 * .0254, 9.81, 1.0e-6                                      # metres, m/s2, m2/s for water


def run(a, device, last=7.4):
    """a: cells across the column. The slice is one cell thick and repeats sideways, so walls at front and back are left out."""
    speed = .04; g = speed ** 2 / a; nu = speed * a * NU / (math.sqrt(GRAVITY * WIDTH) * WIDTH)
    fill = np.zeros((1, int(2.5 * a), int(8.5 * a)), np.float32); fill[:, :2 * a, :a] = 1
    t = Tank(fill, g, nu, periodic_z=True, device=device); start = t.water(); every = max(1, a // 4); rows = []; begin = time.perf_counter()
    while True:
        t.advance(every); f = t.level()[0]; wet = np.flatnonzero(f[0] > .5); front = 0.
        if len(wet): k = wet[-1]; front = (k + 1 + (f[0, k + 1] if k + 1 < f.shape[1] else 0)) / a
        rows.append((t.steps * speed / a * math.sqrt(2), front))
        if front > last or rows[-1][0] > 9 or not np.isfinite(front): break
    wp.synchronize_device(t.device); spent = time.perf_counter() - begin; T, Z = np.array(rows).T; Z = np.maximum.accumulate(Z)
    when = lambda z: float(np.interp(z, Z, T)) if Z[-1] >= z else float("nan")
    shift = 1.19 - when(1.44); front = {z: round(when(z) + shift, 3) for z in MEASURED}
    errors = {z: round(100 * (front[z] / (sum(m) / 2) - 1), 1) for z, m in MEASURED.items()}
    return dict(cells_across=a, cells=t.cells, steps=t.steps, seconds=round(spent, 1), million_updates_per_second=round(t.cells * t.steps / spent / 1e6, 1), clock_shift=round(shift, 3),
                front_times=front, front_error_percent=errors, worst_front_error_percent=max(map(abs, errors.values())), water_change_percent=round(100 * (t.water() / start - 1), 5)), t


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--width", type=int, nargs="+", default=[16, 32]); p.add_argument("--processor", action="store_true"); p.add_argument("--out", type=pathlib.Path); p = p.parse_args()
    wp.config.quiet = True; wp.init(); card = wp.is_cuda_available() and not p.processor; print("Running on the", "graphics card" if card else "processor"); runs = []
    for a in p.width:
        r, _ = run(a, "cuda:0" if card else "cpu"); runs.append(r)
        print("%d cells across: %d steps in %.0f s, %.1f million updates a second. Worst front error %.1f%%, water changed %.4f%%" % (a, r["steps"], r["seconds"], r["million_updates_per_second"], r["worst_front_error_percent"], r["water_change_percent"]), flush=True)
    print("\n  Z   measured T    " + "".join("%8d" % r["cells_across"] for r in runs))
    for z, m in MEASURED.items(): print("%.2f  %.2f to %.2f  " % ((z,) + m) + "".join("%8.2f" % r["front_times"][z] for r in runs))
    fine = runs[-1]; checks = dict(front=fine["worst_front_error_percent"] <= LIMITS["front_percent"], water=all(abs(r["water_change_percent"]) <= LIMITS["water_percent"] for r in runs))
    if len(runs) > 1:
        d = max(abs(100 * (fine["front_times"][z] / runs[-2]["front_times"][z] - 1)) for z in MEASURED); print("Largest change between the two finest grids: %.1f%%" % d); checks["grids"] = d <= LIMITS["between_grids_percent"]
    ok = all(checks.values()); print("PASS" if ok else "MISS:", "" if ok else ", ".join(k for k, v in checks.items() if not v))
    if p.out: p.out.write_text(json.dumps(dict(date=time.strftime("%Y-%m-%d %H:%M %Z"), device="graphics card" if card else "processor", limits=LIMITS, checks=checks, passed=ok, runs=runs), indent=1) + "\n")


if __name__ == "__main__": main()
