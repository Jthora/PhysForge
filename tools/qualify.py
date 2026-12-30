#!/usr/bin/env python3
"""Finds out what this computer can do for PhysForge, and proves it. Installs nothing and changes no setting.

    python3 tools/qualify.py                     look, then run every test that can run here (about 5 minutes)
    python3 tools/qualify.py --look              look only (seconds)
    python3 tools/qualify.py --sustain 300       also run one loop for 5 minutes, to see whether heat slows the card
    python3 tools/qualify.py --require-cuda      exit with code 4 unless CUDA really ran
    python3 tools/qualify.py --share             also write a cleaned copy in experiments/computers/

The full report stays in work/reports/, which Git ignores. The shared copy holds only the fields listed in SHARED below.
Exit codes: 0 everything that ran passed, 1 a fault, 2 a wrong or missed answer, 4 no card although one was required,
6 not enough memory, 75 the computer is busy. Plain Python 3.8 or newer.
"""
import argparse, ctypes, json, os, pathlib, platform, re, shutil, subprocess, sys, tempfile, threading, time

HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parent
SHARED = {"date", "revision", "cores", "memory_GB", "processor", "ubuntu", "l4t", "glibc", "cuda_toolkit", "driver_cuda", "compute_capability", "built_in", "routes", "tests"}


def read(p):
    try: return pathlib.Path(p).read_text(errors="replace").replace("\0", "").strip()
    except OSError: return ""


def ask(cmd, minutes=1, env=None):
    """Runs a command. Gives its exit code (None if it is missing or too slow) and its text."""
    try: r = subprocess.run([str(c) for c in cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=60 * minutes, env=dict(os.environ, **(env or {}))); return r.returncode, r.stdout.strip()
    except subprocess.TimeoutExpired: return None, "stopped after %g minutes" % minutes
    except OSError as e: return None, str(e)


def ask_driver():
    """Asks the CUDA driver itself, so that neither nvidia-smi nor a compiler is needed."""
    for name in ("libcuda.so.1", "libcuda.so", "/usr/lib/aarch64-linux-gnu/tegra/libcuda.so.1", "/usr/lib/aarch64-linux-gnu/nvidia/libcuda.so.1"):
        try: c = ctypes.CDLL(name); break
        except OSError: c = None
    if not c: return dict(cards=0, why="the CUDA driver library (libcuda) was not found")
    v = ctypes.c_int(); code = c.cuInit(0); c.cuDriverGetVersion(ctypes.byref(v)); version = "%d.%d" % (v.value // 1000, v.value % 1000 // 10)
    if code: return dict(cards=0, driver_cuda=version, why="the CUDA driver did not start (code %d)" % code + (". Is this account in the group 'video' or 'render'?" if code in (100, 304, 999) else ""))
    c.cuDeviceGetCount(ctypes.byref(v)); n = v.value
    if not n: return dict(cards=0, driver_cuda=version, why="the driver sees no card")
    d = ctypes.c_int(); c.cuDeviceGet(ctypes.byref(d), 0)
    def fact(k): c.cuDeviceGetAttribute(ctypes.byref(v), k, d); return v.value
    return dict(cards=n, driver_cuda=version, compute_capability="%d.%d" % (fact(75), fact(76)), built_in=bool(fact(18)), multiprocessors=fact(16), managed_memory=bool(fact(83)), managed_while_card_runs=bool(fact(89)), reads_ordinary_memory=bool(fact(88)))


def look(root="/", driver=ask_driver, which=shutil.which, run=ask):
    """Collects facts. root, driver, which and run can be replaced by the tests."""
    r = pathlib.Path(root); f = dict(processor=platform.machine(), cores=len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count())
    rel = dict(re.findall(r'^(\w+)="?([^"\n]*)', read(r / "etc/os-release"), re.M)); f["ubuntu"] = rel.get("VERSION_ID", "") if rel.get("ID") == "ubuntu" else ""
    mem = read(r / "proc/meminfo"); g = lambda k: round(int(re.search(k + r":\s+(\d+)", mem).group(1)) / 1048576, 1) if mem else None
    f["memory_GB"], f["memory_free_GB"] = g("MemTotal"), g("MemAvailable")
    m = re.search(r"R(\d+).*?REVISION: ([\d.]+)", read(r / "etc/nv_tegra_release")); f["l4t"] = "%s.%s" % m.groups() if m else ""
    f["glibc"] = (re.search(r"[\d.]+$", (run(["getconf", "GNU_LIBC_VERSION"])[1] or "").strip()) or [""])[0] if sys.platform == "linux" or root != "/" else ""
    nvcc = which("nvcc") or next((str(p) for p in [r / "usr/local/cuda/bin/nvcc"] if p.exists()), None); f["nvcc"] = nvcc or ""
    m = re.search(r"release ([\d.]+)", run([nvcc, "--version"])[1]) if nvcc else None; f["cuda_toolkit"] = m.group(1) if m else ""
    f["compilers"] = {n: which(n) for n in ("c++", "g++", "clang++", "nvc++", "acpp") if which(n)}
    f["openfoam"] = next((v for v in ("openfoam2612", "openfoam2606", "openfoam2512", "openfoam2206", "openfoam") if which(v)), "") or ("OPENFOAM_CMD" if os.environ.get("OPENFOAM_CMD") else "")
    f["tegrastats"], f["perf"] = bool(which("tegrastats")), bool(which("perf")); f.update(driver()); return f


def number(v): return tuple(int(x) for x in re.findall(r"\d+", v or "")[:2]) or (0,)


def routes(f):
    """What each way to the card needs here. They are independent: one being blocked says nothing about the others."""
    r = {}; card = f.get("cards", 0) > 0; nocard = f.get("why", "no card")
    put = lambda k, ready, why: r.__setitem__(k, dict(ready=bool(ready), why=why))
    put("native CUDA", card and f["nvcc"], "ready to test" if card and f["nvcc"] else nocard if not card else "the compiler nvcc is missing. On NVIDIA's ARM systems it comes with the package cuda-toolkit or nvidia-jetpack")
    old = number(f["glibc"]) < (2, 34) or number(f.get("driver_cuda")) < (12, 0)
    put("Warp", card, nocard if not card else "use Warp 1.8.1 for CUDA 11: the newest version needs glibc 2.34 and CUDA 12" if old else "use the newest Warp for CUDA %d" % (13 if number(f.get("driver_cuda")) >= (13, 0) else 12))
    put("OpenFOAM on the processor", f["openfoam"], "found " + f["openfoam"] if f["openfoam"] else "not installed")
    ways = [n for n in ("nvc++", "acpp") if n in f["compilers"]]
    put("OpenFOAM on the card", card and ways, nocard if not card else "try " + " and ".join(ways) if ways else "neither nvc++ nor AdaptiveCpp's acpp is installed. The third way, nvcc, needs new code: docs/openfoam-source-map.md")
    return r


class Watch(threading.Thread):
    """Notes how busy and how hot the computer is during a test, with NVIDIA's tegrastats if it is there."""
    def __init__(s, there): super().__init__(daemon=True); s.on, s.busy, s.hot, s.there, s.p = True, [], [], there, None; s.start()
    def run(s):
        if s.there:
            try: s.p = subprocess.Popen(["tegrastats", "--interval", "500"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, universal_newlines=True)
            except OSError: s.p = None
        if s.p:
            for line in s.p.stdout:
                b, h = parse_tegrastats(line); s.busy += b; s.hot += h
                if not s.on: break
        else:
            while s.on:
                h = [int(t) / 1000 for t in (read(z) for z in pathlib.Path("/sys/class/thermal").glob("thermal_zone*/temp")) if re.fullmatch(r"\d+", t)]
                s.hot += [max(h)] if h else []; time.sleep(.5)
    def stop(s):
        s.on = False
        if s.p: s.p.terminate()
        return dict(card_busy_percent=round(sum(s.busy) / len(s.busy)) if s.busy else None, card_busiest_percent=max(s.busy) if s.busy else None, hottest_C=round(max(s.hot), 1) if s.hot else None)


def parse_tegrastats(line):
    return [int(x) for x in re.findall(r"GR3D_FREQ (\d+)%", line)], [max(float(x) for x in t)] if (t := re.findall(r"@([\d.]+)C", line)) else []


def native(f, a, tmp):
    """Builds and runs check.cu. The -arch comes from the card, with nvcc's own default as the fallback."""
    arch = "sm_" + f["compute_capability"].replace(".", ""); exe = tmp / "check"; tried = []
    for extra in (["-arch=" + arch], []):
        code, text = ask([f["nvcc"], "-O3", "-std=c++14"] + extra + [HERE / "cuda_check/check.cu", "-o", exe], 5); tried.append(dict(flags=" ".join(extra) or "default", built=code == 0, message="" if code == 0 else clean(text)[-600:]))
        if code == 0: break
    else: return dict(outcome="fault", stage="build", builds=tried)
    w = Watch(f["tegrastats"]); code, text = ask([exe, "--side"] + a.side + ["--sustain", a.sustain], 10 + a.sustain / 60); seen = w.stop()
    try: data = json.loads(text)
    except ValueError: data = dict(text=clean(text)[-600:])
    return dict(outcome={0: "passed", 2: "wrong answer", 4: "no card", 6: "not enough memory"}.get(code, "fault"), ran_on_card=code in (0, 2), builds=tried, watch=seen, result=data)


def compilers(f, tmp):
    """Tries the 20-line loop with each compiler that could build OpenFOAM's card version."""
    cc = (f.get("compute_capability") or "").replace(".", ""); src = HERE / "compiler_trial/loop.cpp"; tries = []
    if "nvc++" in f["compilers"]:
        for flags in (["-gpu=cc%s,mem:managed" % cc], ["-gpu=cc%s,managed" % cc], ["-gpu=cc%s,mem:unified" % cc], ["-gpu=managed"]): tries.append(("nvc++", ["-O3", "-std=c++17", "-stdpar=gpu"] + flags, {"NVCOMPILER_ACC_NOTIFY": "1"}))
    if "acpp" in f["compilers"]: tries.append(("acpp", ["-O3", "-std=c++17", "--acpp-stdpar", "--acpp-targets=generic"], {"ACPP_VISIBILITY_MASK": "cuda", "ACPP_DEBUG_LEVEL": "3"}))
    out = []
    base = f["compilers"].get("c++")
    if base: code, text = ask([base, "-O3", "-std=c++17", "-DSERIAL", src, "-o", tmp / "serial"], 2); out.append(dict(compiler="c++ on one core", built=code == 0, answer=ask([tmp / "serial"])[1][-60:] if code == 0 else clean(text)[-400:]))
    for name, flags, env in tries:
        exe = tmp / "loop"; code, text = ask([f["compilers"][name]] + flags + [src, "-o", exe], 5); t = dict(compiler=name, flags=" ".join(flags), built=code == 0)
        if code == 0: w = Watch(f["tegrastats"]); code, text = ask([exe], 2, env); seen = w.stop(); t.update(right="RIGHT" in text, answer=(re.findall(r"(?:RIGHT|WRONG).*", text) or [""])[0], launches_seen=len(re.findall(r"launch|kernel", text, re.I)), watch=seen)
        t["message"] = "" if t.get("right") else clean(text)[-600:]; out.append(t)
    return out


def clean(text):
    """Takes names and private paths out of error text."""
    home, host = str(pathlib.Path.home()), platform.node()
    for a, b in ((str(ROOT), "<physforge>"), (home, "<home>"), (host, "<computer>") if len(host) > 2 else ("\0", ""), (os.environ.get("USER") or "\0", "<user>")): text = text.replace(a, b)
    return re.sub(r"\b\d{1,3}(\.\d{1,3}){3}\b", "<address>", re.sub(r"/(home|Users)/[^/\s:]+", "<home>", text))


def warp_python(given):
    for p in [given, ROOT / "work/gpu-env/bin/python", ROOT.parent / "output/compute/gpu-env/bin/python", sys.executable]:
        if p and pathlib.Path(p).exists() and ask([p, "-c", "import warp, numpy"])[0] == 0: return p


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--look", action="store_true"); a.add_argument("--require-cuda", action="store_true"); a.add_argument("--share", action="store_true"); a.add_argument("--sustain", type=float, default=10)
    a.add_argument("--side", nargs="+", default=["64", "96"], help="cells along each side of the test meshes"); a.add_argument("--python", help="a Python that has Warp and NumPy"); a.add_argument("--keep-free", type=float, default=4, help="GB of memory to leave for other programs"); a = a.parse_args()
    f = look(); r = routes(f); out = dict(date=time.strftime("%Y-%m-%d %H:%M %Z"), revision=ask(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"])[1], **f, routes=r, tests={}); T = out["tests"]
    for k in ("processor", "cores", "memory_GB", "memory_free_GB", "ubuntu", "l4t", "glibc", "driver_cuda", "cuda_toolkit", "compute_capability", "built_in"): print("%-22s %s" % (k.replace("_", " "), f.get(k, "") if f.get(k) not in ("", None) else "-"))
    print("\nWays to use this computer"); [print("  %-8s %-26s %s" % ("ready" if v["ready"] else "blocked", k, v["why"])) for k, v in r.items()]
    if not a.look:
        if f["memory_free_GB"] and f["memory_free_GB"] - 2 < a.keep_free: print("\nBusy: these tests need about 2 GB, and %.1f GB is free" % f["memory_free_GB"]); sys.exit(75)
        with tempfile.TemporaryDirectory() as d:
            tmp = pathlib.Path(d)
            if r["native CUDA"]["ready"]: print("\nNative CUDA ...", flush=True); T["native CUDA"] = native(f, a, tmp)
            else: T["native CUDA"] = dict(outcome="skipped", why=r["native CUDA"]["why"])
            print("Compilers for OpenFOAM ...", flush=True); T["compilers"] = compilers(f, tmp)
            if f["compilers"].get("c++"): code, text = ask(["bash", HERE / "memory_speed/run.sh"], 5); T["memory speed"] = dict(outcome="passed" if code == 0 else "fault", lines=[l for l in clean(text).splitlines() if "GB/s" in l or "FAIL" in l or "rror" in l or "fault" in l][:10])
            py = warp_python(a.python); solver = ROOT / "solver/dam_break.py"
            if not py: T["Warp"] = dict(outcome="skipped", why="no Python with Warp and NumPy was found")
            else:
                on = f.get("cards", 0) > 0; need = ["--require-cuda"] if on else ["--device", "cpu"]; print("Water solver, on the %s ..." % ("card" if on else "processor"), flush=True); T["Warp"] = {}
                for name, args in [("same answer as the processor", ["--same-as-processor"])] + ([("same answer with recorded steps", ["--same-as-processor", "--record"]), ("1952 experiment", ["--width", "32", "64", "96"]), ("1952 experiment, recorded steps", ["--width", "32", "64", "96", "--record"])] if on else [("1952 experiment, coarse", ["--width", "16", "32"])]):
                    j = tmp / "w.json"; j.exists() and j.unlink(); w = Watch(f["tegrastats"]); code, text = ask([py, solver] + args + need + ["--out", j], 15); seen = w.stop()
                    T["Warp"][name] = dict(outcome={0: "passed", 2: "missed a mark", 4: "no card"}.get(code, "fault"), watch=seen, result=json.loads(j.read_text()) if j.exists() else clean(text)[-600:])
    ran = [t for t in [T.get("native CUDA", {})] + (list(T["Warp"].values()) if isinstance(T.get("Warp", {}).get("same answer as the processor"), dict) else []) if t]
    cuda = T.get("native CUDA", {}).get("ran_on_card") or (f.get("cards", 0) > 0 and any(t.get("outcome") in ("passed", "missed a mark") for t in ran[1:])); out["cuda_really_ran"] = bool(cuda)
    d = ROOT / "work/reports"; d.mkdir(parents=True, exist_ok=True); p = d / time.strftime("qualify-%Y-%m-%d-%H%M%S.json"); p.write_text(json.dumps(out, indent=1) + "\n")
    if not a.look:
        print("\nResults"); print("  %-34s %s" % ("native CUDA", T["native CUDA"]["outcome"]))
        for t in T["compilers"]: print("  %-34s %s" % (t["compiler"], t.get("answer") or "did not build"))
        for l in T.get("memory speed", {}).get("lines", []): print("  " + l)
        for k, t in (T["Warp"].items() if "outcome" not in T["Warp"] else [("Warp", T["Warp"])]): print("  %-34s %s" % (k, t["outcome"]))
        print("  CUDA really ran: %s" % ("yes" if cuda else "NO"))
    print("\nPrivate report: %s" % p.relative_to(ROOT))
    if a.share:
        e = ROOT / "experiments/computers"; e.mkdir(parents=True, exist_ok=True); q = e / ("%s-%s.json" % ("cc" + f["compute_capability"].replace(".", "") if f.get("cards") else "processor", time.strftime("%Y-%m-%d-%H%M")))
        q.write_text(clean(json.dumps(dict({k: v for k, v in out.items() if k in SHARED}, cuda_really_ran=out["cuda_really_ran"]), indent=1)) + "\n"); print("Cleaned copy to read and commit: %s" % q.relative_to(ROOT))
    bad = [t["outcome"] for t in ran]
    sys.exit(4 if a.require_cuda and not cuda else 1 if "fault" in bad else 6 if "not enough memory" in bad else 2 if {"wrong answer", "missed a mark"} & set(bad) else 0)


if __name__ == "__main__": main()
