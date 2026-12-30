"""Checks qualify.py against pretend computers, so no graphics card is needed:  python3 -m unittest discover tests"""
import pathlib, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import qualify as q

CARD = dict(cards=1, compute_capability="8.7", built_in=True)
# Written from NVIDIA's published version tables, not copied from a computer.
OLDER = dict(files={"etc/os-release": 'ID=ubuntu\nVERSION_ID="20.04"', "etc/nv_tegra_release": "# R35 (release), REVISION: 4.1, GCID: 0, BOARD: x", "proc/meminfo": "MemTotal: 31457280 kB\nMemAvailable: 20971520 kB"}, glibc="glibc 2.31", nvcc="release 11.4, V11.4.315", driver="11.4")
NEWER = dict(files={"etc/os-release": 'ID=ubuntu\nVERSION_ID="22.04"', "etc/nv_tegra_release": "# R36 (release), REVISION: 4.0, GCID: 0, BOARD: x", "proc/meminfo": "MemTotal: 31457280 kB\nMemAvailable: 20971520 kB"}, glibc="glibc 2.35", nvcc="release 12.6, V12.6.68", driver="12.6")


def pretend(kind, tools=("nvcc", "c++"), driver=None):
    with tempfile.TemporaryDirectory() as d:
        for name, text in kind["files"].items(): p = pathlib.Path(d) / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text)
        return q.look(d, driver or (lambda: dict(CARD, driver_cuda=kind["driver"])), lambda n: "/pretend/" + n if n in tools else None, lambda c, *a: (0, kind["glibc"] if c[0] == "getconf" else kind["nvcc"]))


class Computers(unittest.TestCase):
    def test_older_system(self):
        f = pretend(OLDER); r = q.routes(f)
        self.assertEqual((f["l4t"], f["glibc"], f["cuda_toolkit"], f["memory_GB"]), ("35.4.1", "2.31", "11.4", 30.0))
        self.assertTrue(r["native CUDA"]["ready"]); self.assertIn("1.8.1", r["Warp"]["why"]); self.assertFalse(r["OpenFOAM on the card"]["ready"])

    def test_newer_system(self):
        r = q.routes(pretend(NEWER, ("nvcc", "nvc++", "acpp"))); self.assertIn("CUDA 12", r["Warp"]["why"]); self.assertIn("nvc++ and acpp", r["OpenFOAM on the card"]["why"])

    def test_missing_driver(self):
        r = q.routes(pretend(OLDER, driver=lambda: dict(cards=0, why="no driver")))
        for k in ("native CUDA", "Warp", "OpenFOAM on the card"): self.assertEqual((r[k]["ready"], r[k]["why"]), (False, "no driver"))

    def test_missing_compiler_blocks_only_native(self):
        r = q.routes(pretend(OLDER, ())); self.assertFalse(r["native CUDA"]["ready"]); self.assertIn("nvcc is missing", r["native CUDA"]["why"]); self.assertTrue(r["Warp"]["ready"])

    def test_versions_are_numbers_not_text(self): self.assertLess(q.number("2.4"), q.number("2.34"))

    def test_tegrastats(self): self.assertEqual(q.parse_tegrastats("RAM 1/2MB CPU [5%@1190] GR3D_FREQ 87% cpu@45.5C tj@51.25C"), ([87], [51.25]))

    def test_shared_text_has_no_private_paths(self):
        t = q.clean("/home/somebody/a.cu: error at 192.168.1.20 " + str(pathlib.Path.home())); self.assertNotIn("somebody", t); self.assertNotIn("192.168", t); self.assertNotIn(str(pathlib.Path.home()), t)
        self.assertFalse({"openfoam", "nvcc", "compilers", "perf"} & q.SHARED)


if __name__ == "__main__": unittest.main()
