#!/usr/bin/env python3
"""First test of the water-surface solver: a column of water collapses, and the front is timed against a 1952 experiment.

    python solver/dam_break.py                      two grids; a few seconds on a laptop processor. Not yet timed on a graphics card
    python solver/dam_break.py --width 16           one coarse grid, for a quick look
    python solver/dam_break.py --require-cuda       stops with code 4 instead of using the processor
    python solver/dam_break.py --same-as-processor  does the card give the processor's answer? Compares every cell

Exit codes: 0 passed, 2 finished but missed a mark, 4 no card. A miss is a real result. Save it.

Measured: J. C. Martin and W. J. Moyce, Phil. Trans. Royal Society A 244 (1952), Table 2: a column 2.25 inches wide and twice
as tall. Z is how far the front has run, in column widths. T is time times sqrt(2 g / width). They could not time the release
exactly, so they set T = 1.19 at Z = 1.44 for every run, and we shift our clock the same way.
"""
import argparse, json, math, pathlib, sys, time
import numpy as np
import warp as wp
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); from free_surface import Tank, pick_device

# Z: slowest and fastest reading of T for the 2.25-inch column (read from a scan)
MEASURED = {1.89: (1.61, 1.67), 2.33: (1.99, 2.02), 2.78: (2.35, 2.39), 3.22: (2.62, 2.74), 3.67: (2.93, 3.08), 4.11: (3.21, 3.46), 5.0: (4.06, 4.09), 5.89: (4.45, 4.50), 7.0: (5.11, 5.16)}
LIMITS = dict(front_percent=10, water_percent=.1, between_grids_percent=5, cells_differing_percent=.1)
WIDTH, GRAVITY, NU = 2.25 * .0254, 9.81, 1.0e-6                                      # metres, m/s2, m2/s for water


def start(a, device, record=False):
    """a: cells across the column. The slice is one cell thick and repeats sideways, so walls at front and back are left out."""
    speed = .04; g = speed ** 2 / a; nu = speed * a * NU / (math.sqrt(GRAVITY * WIDTH) * WIDTH)
    fill = np.zeros((1, int(2.5 * a), int(8.5 * a)), np.float32); fill[:, :2 * a, :a] = 1
    return Tank(fill, g, nu, periodic_z=True, device=device, record=record), speed


def same_as_processor(device, record, a=32, steps=600):
    """Same start, same steps, two devices. Splashes grow tiny rounding differences later on, so this stops early, at about T = 1."""
    (p, _), (c, _) = start(a, "cpu"), start(a, device, record); p.advance(steps); c.advance(steps); wp.synchronize_device(c.device)
    gap = np.abs(p.level() - c.level()); wrong = float((gap > .01).mean() * 100); w = abs(c.water() / p.water() - 1) * 100
    r = dict(cells_across=a, steps=steps, largest_fill_difference=float(gap.max()), cells_differing_percent=round(wrong, 4), water_difference_percent=round(w, 6))
    r["passed"] = wrong <= LIMITS["cells_differing_percent"] and w <= .001; return r


def run(a, device, record=False, last=7.4):
    t, speed = start(a, device, record); start_water = t.water(); every = max(2, a // 4 // 2 * 2); rows = []; begin = time.perf_counter()
    while True:
        t.advance(every); front = t.front() / a
        rows.append((t.steps * speed / a * math.sqrt(2), front))
        if front > last or rows[-1][0] > 9 or not np.isfinite(front): break
    wp.synchronize_device(t.device); spent = time.perf_counter() - begin; T, Z = np.array(rows).T; Z = np.maximum.accumulate(Z)
    when = lambda z: float(np.interp(z, Z, T)) if Z[-1] >= z else float("nan")
    shift = 1.19 - when(1.44); front = {z: round(when(z) + shift, 3) for z in MEASURED}
    errors = {z: round(100 * (front[z] / (sum(m) / 2) - 1), 1) for z, m in MEASURED.items()}
    return dict(cells_across=a, cells=t.cells, steps=t.steps, seconds=round(spent, 1), million_updates_per_second=round(t.cells * t.steps / spent / 1e6, 1), clock_shift=round(shift, 3),
                front_times=front, front_error_percent=errors, worst_front_error_percent=max(map(abs, errors.values())), water_change_percent=round(100 * (t.water() / start_water - 1), 5)), t


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--width", type=int, nargs="+", default=[16, 32]); p.add_argument("--device", default="auto", help="auto, cpu or cuda:0"); p.add_argument("--require-cuda", action="store_true"); p.add_argument("--record", action="store_true", help="on a card, replay recorded steps (a CUDA graph)"); p.add_argument("--same-as-processor", action="store_true"); p.add_argument("--out", type=pathlib.Path); p = p.parse_args()
    device = pick_device(p.device, p.require_cuda); card = device.startswith("cuda"); print("Running on the", "graphics card" if card else "processor", flush=True); runs = []
    about = dict(date=time.strftime("%Y-%m-%d %H:%M %Z"), warp=wp.config.version, device="graphics card" if card else "processor", recorded_steps=p.record and card, limits=LIMITS)
    if p.same_as_processor:
        r = same_as_processor(device, p.record); print(json.dumps(r, indent=1)); print("PASS" if r["passed"] else "MISS: the two devices disagree")
        if p.out: p.out.write_text(json.dumps(dict(about, same_as_processor=r, passed=r["passed"]), indent=1) + "\n")
        sys.exit(0 if r["passed"] else 2)
    for a in p.width:
        r, _ = run(a, device, p.record); runs.append(r)
        print("%d cells across: %d steps in %.0f s, %.1f million updates a second. Worst front error %.1f%%, water changed %.4f%%" % (a, r["steps"], r["seconds"], r["million_updates_per_second"], r["worst_front_error_percent"], r["water_change_percent"]), flush=True)
    print("\n  Z   measured T    " + "".join("%8d" % r["cells_across"] for r in runs))
    for z, m in MEASURED.items(): print("%.2f  %.2f to %.2f  " % ((z,) + m) + "".join("%8.2f" % r["front_times"][z] for r in runs))
    fine = runs[-1]; checks = dict(front=fine["worst_front_error_percent"] <= LIMITS["front_percent"], water=all(abs(r["water_change_percent"]) <= LIMITS["water_percent"] for r in runs))
    if len(runs) > 1:
        d = max(abs(100 * (fine["front_times"][z] / runs[-2]["front_times"][z] - 1)) for z in MEASURED); print("Largest change between the two finest grids: %.1f%%" % d); checks["grids"] = d <= LIMITS["between_grids_percent"]
    ok = all(checks.values()); print("PASS" if ok else "MISS:", "" if ok else ", ".join(k for k, v in checks.items() if not v))
    if p.out: p.out.write_text(json.dumps(dict(about, checks=checks, passed=ok, runs=runs), indent=1) + "\n")
    sys.exit(0 if ok else 2)


if __name__ == "__main__": main()
