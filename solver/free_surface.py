"""A small water-surface solver for graphics cards, written with NVIDIA Warp. The same code also runs on a processor.

Method: lattice Boltzmann with a tracked surface. Each cell is gas, surface or water. Only water is solved, and the air
is a constant pressure. Water moves between cells as mass, so the amount can be checked exactly. Written from these papers:
  Koerner and others, 2005, J. Statistical Physics 121, 179-196 (the method)
  Schwarzmeier and Ruede, 2022, arXiv 2207.13962 (what to do at the surface; we use their variant "OM")
Units are cells and steps. The water's density is 1. Values f are stored as the difference from still water.
"""
import warp as wp

GAS, SURFACE, WATER, WALL = 0, 1, 2, 3
FILLS, EMPTIES = 4, 5                                   # surface cells about to become water or gas
C = [(0,0,0),(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1),(1,1,0),(-1,-1,0),(1,-1,0),(-1,1,0),
     (1,0,1),(-1,0,-1),(1,0,-1),(-1,0,1),(0,1,1),(0,-1,-1),(0,1,-1),(0,-1,1)]
BACK = [C.index(tuple(-v for v in c)) for c in C]
vec19 = wp.types.vector(length=19, dtype=wp.float32)
int19 = wp.types.vector(length=19, dtype=wp.int32)
CX, CY, CZ = (int19(*c) for c in zip(*C))
WT, OPP = vec19(*([1 / 3] + [1 / 18] * 6 + [1 / 36] * 12)), int19(*BACK)


@wp.struct
class Box:
    n: wp.vec3i                                         # cells in x, y (up) and z
    periodic_z: wp.int32
    gravity: wp.float32
    viscosity: wp.float32
    eddy: wp.float32                                    # Smagorinsky constant squared, for turbulence too small to see


@wp.func
def neighbour(b: Box, i: int, dx: int, dy: int, dz: int):
    """Index of the cell next door, or -1 outside the tank."""
    x = i % b.n[0] + dx; y = (i // b.n[0]) % b.n[1] + dy; z = i // (b.n[0] * b.n[1]) + dz
    if b.periodic_z == 1: z = (z + b.n[2]) % b.n[2]
    if x < 0 or y < 0 or z < 0 or x >= b.n[0] or y >= b.n[1] or z >= b.n[2]: return -1
    return x + b.n[0] * (y + b.n[1] * z)


@wp.func
def equilibrium(q: int, rho: wp.float32, u: wp.vec3):
    cu = float(CX[q]) * u[0] + float(CY[q]) * u[1] + float(CZ[q]) * u[2]
    return WT[q] * (rho + 3.0 * cu + 4.5 * cu * cu - 1.5 * wp.dot(u, u))


@wp.kernel
def set_up(b: Box, fill: wp.array(dtype=wp.float32), flag: wp.array(dtype=wp.int32), surface_y: wp.float32,
           f: wp.array(dtype=wp.float32, ndim=2), mass: wp.array(dtype=wp.float32), vel: wp.array(dtype=wp.vec3)):
    """Still water, with the pressure of its own weight below height surface_y."""
    i = wp.tid(); rho = float(0.0)
    if flag[i] == WATER: rho = 3.0 * b.gravity * wp.max(0.0, surface_y - float((i // b.n[0]) % b.n[1]) - 0.5)
    for q in range(19): f[q, i] = WT[q] * rho
    mass[i] = fill[i] * (1.0 + rho); vel[i] = wp.vec3(0.0, 0.0, 0.0)


@wp.kernel
def move(b: Box, f: wp.array(dtype=wp.float32, ndim=2), g: wp.array(dtype=wp.float32, ndim=2), flag: wp.array(dtype=wp.int32),
         mark: wp.array(dtype=wp.int32), mass: wp.array(dtype=wp.float32), new_mass: wp.array(dtype=wp.float32),
         extra: wp.array(dtype=wp.float32), fill: wp.array(dtype=wp.float32), vel: wp.array(dtype=wp.vec3),
         new_vel: wp.array(dtype=wp.vec3), density: wp.array(dtype=wp.float32)):
    """One step for one cell: collect from the neighbours, count the water that crossed, then let the values relax."""
    i = wp.tid(); me = flag[i]; mark[i] = me; new_mass[i] = mass[i]; new_vel[i] = vel[i]; density[i] = 0.0
    if me == GAS or me == WALL: return
    h = vec19(); rho = float(0.0); m = wp.vec3(0.0, 0.0, 0.0); water = mass[i] + extra[i]; u0 = vel[i]
    for q in range(19):
        j = neighbour(b, i, -CX[q], -CY[q], -CZ[q]); out = f[OPP[q], i]; v = float(0.0); kind = int(WALL)
        if j >= 0: kind = flag[j]
        if kind == WALL: v = out                                                       # bounces off
        elif kind == GAS: v = equilibrium(q, 0.0, u0) + equilibrium(OPP[q], 0.0, u0) - out      # air pressure
        else:
            v = f[q, j]
            if q > 0:
                share = float(1.0)
                if me == SURFACE and kind == SURFACE: share = 0.5 * (fill[i] + fill[j])
                water += share * (v - out)
        h[q] = v; rho += v; m += v * wp.vec3(float(CX[q]), float(CY[q]), float(CZ[q]))
    u = m + wp.vec3(0.0, -0.5 * b.gravity, 0.0); size = wp.length(u)
    if size > 0.3: u = u * (0.3 / size)                                                # keeps lone droplets stable
    xx = float(0.0); yy = float(0.0); zz = float(0.0); xy = float(0.0); xz = float(0.0); yz = float(0.0)
    for q in range(1, 19):
        d = h[q] - equilibrium(q, rho, u); a = float(CX[q]); c = float(CY[q]); e = float(CZ[q])
        xx += a * a * d; yy += c * c * d; zz += e * e * d; xy += a * c * d; xz += a * e * d; yz += c * e * d
    stress = wp.sqrt(xx * xx + yy * yy + zz * zz + 2.0 * (xy * xy + xz * xz + yz * yz))
    tau = 3.0 * b.viscosity + 0.5; tau = 0.5 * (tau + wp.sqrt(tau * tau + 25.4558 * b.eddy * stress)); w = 1.0 / tau
    for q in range(19):
        cu = float(CX[q]) * u[0] + float(CY[q]) * u[1] + float(CZ[q]) * u[2]
        push = -b.gravity * WT[q] * (3.0 * (float(CY[q]) - u[1]) + 9.0 * cu * float(CY[q]))
        g[q, i] = h[q] + w * (equilibrium(q, rho, u) - h[q]) + (1.0 - 0.5 * w) * push
    new_mass[i] = water; new_vel[i] = u; density[i] = rho
    if me == SURFACE:
        if water > 1.001 * (1.0 + rho): mark[i] = FILLS
        elif water < -0.001 * (1.0 + rho): mark[i] = EMPTIES


@wp.kernel
def settle_marks(b: Box, mark: wp.array(dtype=wp.int32), out: wp.array(dtype=wp.int32)):
    """A filling cell needs surface cells around it, so its neighbours may not empty, and its gas neighbours join in."""
    i = wp.tid(); me = mark[i]; out[i] = me
    if me != GAS and me != EMPTIES: return
    for q in range(1, 19):
        j = neighbour(b, i, CX[q], CY[q], CZ[q])
        if j >= 0 and mark[j] == FILLS: out[i] = SURFACE; return


@wp.kernel
def convert(b: Box, before: wp.array(dtype=wp.int32), mark: wp.array(dtype=wp.int32), flag: wp.array(dtype=wp.int32),
            g: wp.array(dtype=wp.float32, ndim=2), mass: wp.array(dtype=wp.float32), vel: wp.array(dtype=wp.vec3),
            new_vel: wp.array(dtype=wp.vec3), density: wp.array(dtype=wp.float32), fill: wp.array(dtype=wp.float32),
            share: wp.array(dtype=wp.float32)):
    """Gives every cell its new kind, and works out the water that no longer fits in it."""
    i = wp.tid(); me = mark[i]; now = int(me); rho = float(density[i]); share[i] = 0.0; vel[i] = new_vel[i]
    if me == WALL: flag[i] = WALL; fill[i] = 0.0; return
    if me == FILLS: now = WATER
    if me == EMPTIES: now = GAS
    if now == WATER:                                                                   # water may not touch gas
        for q in range(1, 19):
            j = neighbour(b, i, CX[q], CY[q], CZ[q])
            if j >= 0 and mark[j] == EMPTIES: now = SURFACE
    if before[i] == GAS and now == SURFACE:                                            # new surface cell: copy its neighbours' motion
        n = float(0.0); rho = float(0.0); u = wp.vec3(0.0, 0.0, 0.0)
        for q in range(1, 19):
            j = neighbour(b, i, CX[q], CY[q], CZ[q])
            if j >= 0 and (before[j] == WATER or before[j] == SURFACE): n += 1.0; rho += density[j]; u += new_vel[j]
        if n > 0.0: rho = rho / n; u = u / n
        for q in range(19): g[q, i] = equilibrium(q, rho, u)
        vel[i] = u
    full = 1.0 + rho; keep = float(mass[i])
    if now == WATER: keep = full
    elif now == GAS: keep = 0.0
    else: keep = wp.clamp(mass[i], 0.0, full)
    left = mass[i] - keep; n = float(0.0)
    if left != 0.0:
        for q in range(1, 19):
            j = neighbour(b, i, CX[q], CY[q], CZ[q])
            if j >= 0 and (mark[j] == SURFACE or (mark[j] == WATER and before[j] == WATER)): n += 1.0
        if n > 0.0: share[i] = left / n
        else: keep = mass[i]                                                           # nobody to pass it to, so it waits here
    mass[i] = keep; flag[i] = now; fill[i] = 0.0
    if now == WATER: fill[i] = 1.0
    if now == SURFACE: fill[i] = wp.clamp(keep / full, 0.0, 1.0)


@wp.kernel
def collect(b: Box, before: wp.array(dtype=wp.int32), mark: wp.array(dtype=wp.int32), share: wp.array(dtype=wp.float32), extra: wp.array(dtype=wp.float32)):
    """Picks up the water that neighbours could not hold."""
    i = wp.tid(); s = float(0.0)
    if mark[i] == SURFACE or (mark[i] == WATER and before[i] == WATER):
        for q in range(1, 19):
            j = neighbour(b, i, CX[q], CY[q], CZ[q])
            if j >= 0: s += share[j]
    extra[i] = s


@wp.kernel
def add_up(mass: wp.array(dtype=wp.float32), extra: wp.array(dtype=wp.float32), total: wp.array(dtype=wp.float64)):
    i = wp.tid(); wp.atomic_add(total, 0, wp.float64(mass[i]) + wp.float64(extra[i]))


@wp.kernel
def find_front(b: Box, fill: wp.array(dtype=wp.float32), last: wp.array(dtype=wp.int32)):
    """The furthest cell on the floor that is more than half full."""
    x = wp.tid()
    if fill[x] > 0.5: wp.atomic_max(last, 0, x)


def pick_device(name="auto", require_cuda=False):
    """auto, cpu or cuda:0. Never swaps a card for the processor silently: exits with code 4 if a wanted card is missing."""
    import sys
    wp.config.quiet = True; wp.init(); card = wp.is_cuda_available()
    if (require_cuda or name.startswith("cuda")) and (not card or name == "cpu"): print("NO CARD: this run was told to use CUDA, and Warp cannot"); sys.exit(4)
    return ("cuda:0" if card else "cpu") if name == "auto" else name


class Tank:
    def __init__(self, fill, gravity, viscosity, eddy=0.0256, solid=None, periodic_z=False, device=None, record=False):
        """fill: numpy array [z, y, x] from 0 (gas) to 1 (water). solid: the same shape, True where there is a wall.
        record: on a card, replay two recorded steps (a CUDA graph) instead of launching each loop from Python."""
        import numpy as np
        self.shape = fill.shape; nz, ny, nx = fill.shape; self.cells = fill.size; self.device = device = wp.get_device(device)
        b = Box(); b.n = wp.vec3i(nx, ny, nz); b.periodic_z = int(periodic_z); b.gravity = gravity; b.viscosity = viscosity; b.eddy = eddy; self.box = b
        kind = np.where(fill >= 1, WATER, np.where(fill > 0, SURFACE, GAS)).astype(np.int32)
        if solid is not None: kind[solid] = WALL; fill = np.where(solid, 0, fill)
        near = np.zeros(fill.shape, bool)                                              # water beside gas becomes a full surface cell
        for c in C[1:]:
            pad = np.pad(kind == GAS, 1, mode="edge"); near |= pad[tuple(slice(1 + d, pad.shape[k] - 1 + d) for k, d in enumerate((c[2], c[1], c[0])))]
        kind[(kind == WATER) & near] = SURFACE
        one = lambda t, v=None: wp.zeros(self.cells, dtype=t, device=device) if v is None else wp.array(v.reshape(-1), dtype=t, device=device)
        self.f, self.g = (wp.zeros((19, self.cells), dtype=wp.float32, device=device) for _ in "ab")
        self.flag, self.mark, self.mark2 = one(wp.int32, kind), one(wp.int32), one(wp.int32); self.fill = one(wp.float32, fill.astype(np.float32))
        self.mass, self.new_mass, self.extra, self.share, self.density = (one(wp.float32) for _ in range(5)); self.vel, self.new_vel = one(wp.vec3), one(wp.vec3)
        top = float((fill > 0).any(axis=(0, 2)).sum()); self.steps = 0; self.record = bool(record) and device.is_cuda; self.pair = None
        self.total, self.last = wp.zeros(1, dtype=wp.float64, device=device), wp.zeros(1, dtype=wp.int32, device=device)
        wp.launch(set_up, self.cells, [b, self.fill, self.flag, top, self.f, self.mass, self.vel], device=device)

    def advance(self, count):
        if self.record and count > 1:                                                  # two steps, so that the swapped arrays end where they began
            if self.pair is None:
                with wp.ScopedCapture(device=self.device) as c: self._steps(2)
                self.pair = c.graph; self.where = (self.f, self.mass)
            if self.where[0] is self.f and self.where[1] is self.mass:
                for _ in range(count // 2): wp.capture_launch(self.pair)
                self.steps += count // 2 * 2; count = count % 2
        self._steps(count); self.steps += count

    def _steps(self, count):
        b, n, d = self.box, self.cells, self.device
        for _ in range(count):
            wp.launch(move, n, [b, self.f, self.g, self.flag, self.mark, self.mass, self.new_mass, self.extra, self.fill, self.vel, self.new_vel, self.density], device=d)
            wp.launch(settle_marks, n, [b, self.mark, self.mark2], device=d)
            wp.copy(self.mark, self.flag)                                              # the kinds before this step
            wp.launch(convert, n, [b, self.mark, self.mark2, self.flag, self.g, self.new_mass, self.vel, self.new_vel, self.density, self.fill, self.share], device=d)
            wp.launch(collect, n, [b, self.mark, self.mark2, self.share, self.extra], device=d)
            self.f, self.g = self.g, self.f; self.mass, self.new_mass = self.new_mass, self.mass

    def water(self):
        """Total water, added up where the data is."""
        self.total.zero_(); wp.launch(add_up, self.cells, [self.mass, self.extra, self.total], device=self.device); return float(self.total.numpy()[0])

    def front(self):
        """How far the water has run along the floor of the first slice, in cells. Reads back three numbers, not the whole field."""
        self.last.fill_(-1); wp.launch(find_front, self.box.n[0], [self.box, self.fill, self.last], device=self.device); k = int(self.last.numpy()[0])
        if k < 0: return 0.0
        return k + 1 + (float(self.fill[k + 1:k + 2].numpy()[0]) if k + 1 < self.box.n[0] else 0.0)

    def level(self): return self.fill.numpy().reshape(self.shape)
