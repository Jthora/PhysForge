#!/usr/bin/env python3
"""Shows where a running interFoam simulation spends its time. Changes nothing in the simulation.

    python3 tools/profile_openfoam.py --seconds 25        uses 'sample' on a Mac and 'perf' on Linux

It looks at every interFoam process on the computer several hundred times a second and notes which routine is busy.
On Linux, perf may need:  sudo sysctl kernel.perf_event_paranoid=1   (put the old value back afterwards)
"""
import argparse, collections, json, re, shutil, subprocess, sys, tempfile, time

PARTS = [("Smoothing the time-step size", ["fvc::smooth"]), ("Water surface", ["MULES", "interfaceProperties", "gaussConvectionScheme"]), ("Turbulence", ["kOmegaSST", "kEpsilon"])]
WAIT = ("MPI_", "ompi_", "opal_", "mca_", "Pstream")


def part(stack):
    """Names the part of the work from the routine that main() called."""
    j = " ".join(stack); i = stack.index("main") + 1 if "main" in stack else 0; top = stack[i] if i < len(stack) else ""
    if "kOmega" not in top and "GAMGSolver::solve" in j: return "Pressure, solving"
    if "GAMGAgglomeration" in j or "GAMGSolver::GAMGSolver" in j: return "Pressure, preparing the solver"
    for name, words in PARTS:
        if any(w in top for w in words): return name
    return "Other matrix solving" if "solveSegregated" in j else "Building equations and field arithmetic"


def mac(pids, seconds, folder):
    jobs = [(p, "%s/%s" % (folder, p)) for p in pids]
    for p in [subprocess.Popen(["sample", p, str(seconds), "5", "-mayDie", "-file", f], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for p, f in jobs]: p.wait()
    for _, f in jobs:
        rows = []
        for line in open(f).read().split("Call graph:")[1].split("Total number")[0].splitlines():
            m = re.match(r"^([\s+!:|]*)(\d+) (.*)$", line)
            if m:
                if rows and len(m.group(1)) <= rows[0][0]: break                 # the main thread is finished
                rows.append((len(m.group(1)), int(m.group(2)), re.sub(r"\(.*", "", m.group(3)).strip()))
        stack = []
        for i, (depth, n, name) in enumerate(rows):
            while stack and stack[-1][0] >= depth: stack.pop()
            stack.append((depth, name)); below = 0; level = None
            for d, k, _ in rows[i + 1:]:
                if d <= depth: break
                level = level or d
                if d == level: below += k
            if n > below: yield [s[1] for s in stack], n - below


def linux(pids, seconds, folder):
    f = folder + "/perf.data"
    r = subprocess.run(["perf", "record", "-q", "-F", "199", "-g", "-o", f, "-p", ",".join(pids), "--", "sleep", str(seconds)], stderr=subprocess.PIPE, universal_newlines=True)
    if r.returncode: sys.exit("perf could not look at the program:\n" + r.stderr)
    text = subprocess.run(["perf", "script", "-i", f, "-F", "ip,sym"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, universal_newlines=True).stdout
    for block in text.split("\n\n"):
        s = [re.sub(r"\(.*", "", " ".join(l.split()[1:])).strip() for l in block.splitlines() if l.strip()]
        if s: yield s[::-1], 1


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--seconds", type=int, default=25); a.add_argument("--out"); a = a.parse_args()
    pids = subprocess.run(["pgrep", "-x", "interFoam"], stdout=subprocess.PIPE, universal_newlines=True).stdout.split()
    if not pids: sys.exit("No interFoam simulation is running.")
    look = mac if sys.platform == "darwin" else linux
    if look is linux and not shutil.which("perf"): sys.exit("The program 'perf' is missing. On Ubuntu it is in the package linux-tools. OpenFOAM itself runs without it.")
    count, wait = collections.Counter(), collections.Counter()
    with tempfile.TemporaryDirectory() as folder:
        for stack, n in look(pids, a.seconds, folder):
            p = part(stack); count[p] += n
            if any(w in " ".join(stack) for w in WAIT): wait[p] += n
    total = sum(count.values()) or 1; rows = [dict(part=p, percent=round(100 * n / total, 1), of_which_waiting=round(100 * wait[p] / total, 1)) for p, n in count.most_common()]
    print("%d processes, %d samples\n\n%-42s %6s   %s" % (len(pids), total, "Part of the work", "share", "of which waiting for other cores"))
    for r in rows: print("%-42s %5.1f%%   %.1f%%" % (r["part"], r["percent"], r["of_which_waiting"]))
    print("\nIf one part became instant, the whole run would be this many times faster:")
    for r in rows[:5]: print("%-42s %.2f" % (r["part"], 1 / (1 - r["percent"] / 100)))
    if a.out: open(a.out, "w").write(json.dumps(dict(date=time.strftime("%Y-%m-%d %H:%M %Z"), processes=len(pids), samples=total, parts=rows), indent=1) + "\n")


if __name__ == "__main__": main()
