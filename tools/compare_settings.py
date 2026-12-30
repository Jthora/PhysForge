#!/usr/bin/env python3
"""Runs one OpenFOAM case twice, as it is and with one setting changed, and compares time and forces.

    python3 tools/compare_settings.py CASE --file system/fvSolution --entry PIMPLE/rDeltaTSmoothingCoeff --value 0.5
    ... --value 0.1 0.2 0.5            several values share the same unchanged runs
    ... --rounds 3 --steps 60          speed only: takes turns, so that a busy computer affects all alike
    ... --full 4000                    accuracy: runs the changed case from the start and compares the forces (one value)

CASE must be built and split between processors already. It is never changed: the copies go in --work.
Plain Python 3.8 or newer. OPENFOAM_CMD is a command that starts OpenFOAM and accepts -c "command".
"""
import argparse, json, os, pathlib, re, shutil, statistics, subprocess, sys, time


def foam(case, command, log):
    cmd = os.environ.get("OPENFOAM_CMD", "openfoam").split()
    t = time.perf_counter()
    with open(str(case / log), "w") as f: code = subprocess.run(cmd + ["-c", "cd '%s' && %s" % (case, command)], stdout=f, stderr=subprocess.STDOUT).returncode
    if code: sys.exit("OpenFOAM stopped with a fault. Read %s" % (case / log))
    return time.perf_counter() - t


def entry(case, file, name, value): foam(case, "foamDictionary -entry %s -set '%s' %s" % (name, value, file), "log.setting")


def clone(source, target, when):
    """Copies the set-up and one saved moment: 0 for the start, or the newest one."""
    if target.exists(): shutil.rmtree(str(target))
    target.mkdir(parents=True); shutil.copytree(str(source / "system"), str(target / "system"))
    shutil.copytree(str(source / "constant"), str(target / "constant"))
    parts = sorted(source.glob("processor*"))
    for p in parts:
        times = [d.name for d in p.iterdir() if re.fullmatch(r"[\d.]+", d.name)]
        t = "0" if when == "0" else max(times, key=float)
        shutil.copytree(str(p / "constant"), str(target / p.name / "constant")); shutil.copytree(str(p / t), str(target / p.name / t))
    return len(parts), float(t)


def run(case, cores, first, steps, solver="interFoam"):
    entry(case, "system/controlDict", "startFrom", "latestTime"); entry(case, "system/controlDict", "stopAt", "endTime")
    entry(case, "system/controlDict", "endTime", "%g" % (first + steps)); entry(case, "system/controlDict", "writeInterval", "%d" % max(steps, 500))
    foam(case, "mpirun -np %d '%s' -parallel" % (cores, solver), "log.solver")
    clock = [(float(a), float(b)) for a, b in re.findall(r"^ExecutionTime = ([\d.]+) s +ClockTime = (\d+) s", (case / "log.solver").read_text(), re.M)]
    skip = len(clock) // 5                                             # start-up is not counted
    return dict(processor_s=(clock[-1][0] - clock[skip][0]) / (len(clock) - 1 - skip), elapsed_s=(clock[-1][1] - clock[skip][1]) / (len(clock) - 1 - skip))


def drag(case):
    rows = {}
    for p in sorted((case / "postProcessing/forces").glob("*/force.dat"), key=lambda p: float(p.parent.name)):
        for line in open(str(p)):
            if line[0] != "#": v = [float(x) for x in re.sub("[()]", " ", line).split()]; rows[v[0]] = v[1:4]
    k = sorted(rows)[-(len(rows) // 4):]
    return [statistics.mean(rows[t][i] for t in k) for i in range(3)], statistics.pstdev(rows[t][0] for t in k)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("case", type=pathlib.Path); a.add_argument("--file", required=True); a.add_argument("--entry", required=True); a.add_argument("--value", required=True, nargs="+")
    a.add_argument("--solver", default="interFoam", help="program to run; a path for one you built"); a.add_argument("--rounds", type=int, default=3); a.add_argument("--steps", type=int, default=60); a.add_argument("--full", type=int, default=0)
    a.add_argument("--work", type=pathlib.Path, default=pathlib.Path("compare-work")); a.add_argument("--out", type=pathlib.Path); a = a.parse_args()
    if "/" in a.solver: a.solver = str(pathlib.Path(a.solver).resolve())
    source, work = a.case.resolve(), a.work.resolve(); out = dict(entry=a.entry, date=time.strftime("%Y-%m-%d %H:%M %Z"))
    if a.full and len(a.value) > 1: sys.exit("--full takes one value")
    if a.full:
        c = work / "full"; n, t = clone(source, c, "0"); entry(c, a.file, a.entry, a.value[0]); r = run(c, n, t, a.full, a.solver)
        (new, wobble), (old, old_wobble) = drag(c), drag(source)
        out.update(value=a.value[0], steps=a.full, cores=n, elapsed_seconds_per_step=round(r["elapsed_s"], 4), force_before=[round(x, 3) for x in old], force_after=[round(x, 3) for x in new],
                   drag_change_percent=round(100 * (new[0] / old[0] - 1), 2), wobble_before=round(old_wobble, 3), wobble_after=round(wobble, 3))
    else:
        sides = [None] + a.value; t = {v: [] for v in sides}
        for i in range(a.rounds):
            for v in (sides if i % 2 == 0 else sides[::-1]):
                c = work / "speed"; n, first = clone(source, c, "latest")
                if v is not None: entry(c, a.file, a.entry, v)
                t[v].append(round(run(c, n, first, a.steps, a.solver)["processor_s"], 4)); print("round %d  %-10s %.4f s a step" % (i + 1, v or "unchanged", t[v][-1]), flush=True)
        base = statistics.median(t[None])
        out.update(cores=n, steps=a.steps, measured="processor seconds per step", unchanged=t[None], changed={v: dict(seconds=t[v], times_faster=round(base / statistics.median(t[v]), 3)) for v in a.value})
    print(json.dumps(out, indent=1))
    if a.out: a.out.parent.mkdir(parents=True, exist_ok=True); a.out.write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__": main()
