"""Foreground terraces: terrain matched to the reference, dirt tracks, crops and grass."""
import math
import random
import numpy as np
from mathutils import Vector

from .config import P, VALLEY_Z
from .lib import mesh_object, instancer, hide_source, Builder, tube
from .materials import ROW_SPACING

# (x, y, z) read from the painting: foreground, lit mid field, crest
CONTROL = [(-17, 60, -14.5), (2, 55, -13.4), (16, 56, -13.0), (16, 64, -12.5), (-33, 150, -19.4),
           (-39, 186, -19.6), (-15, 150, -15.2), (5, 190, -16.6), (-20, 236, -15.6), (-68, 262, -12.6),
           (7, 262, -19.6), (44, 240, -21.0), (52, 200, -20.0), (-150, 150, -17), (150, 150, -24),
           (-40, 0, -12.5), (40, 0, -12.0), (0, 20, -13.2), (-200, 0, -10), (200, 0, -14),
           (0, -200, -9), (-300, -300, -6), (300, -300, -8), (-250, 280, -16), (250, 280, -30),
           (0, 320, -30), (-120, 330, -28), (130, 330, -38), (0, 80, -14.2), (-60, 90, -16.0),
           (60, 110, -17.0)]

PATH_PIX = [
    [(900, 2262, 53), (770, 2160, 61), (640, 2062, 74), (575, 1992, 95), (545, 1932, 116),
     (556, 1884, 146), (642, 1860, 166), (782, 1840, 186), (962, 1821, 214), (1010, 1808, 252)],
    [(270, 1915, 118), (430, 1896, 132), (556, 1882, 147)],
    [(1028, 1826, 218), (1096, 1868, 172), (1185, 1896, 140), (1282, 1916, 116), (1345, 1930, 104)],
]


def _phi(r):
    return np.where(r > 1e-9, r * r * np.log(np.maximum(r, 1e-9)), 0.0)


class Land:
    def __init__(self):
        c = np.array(CONTROL, float)
        xy, z = c[:, :2] / 100.0, c[:, 2]
        n = len(c)
        A = np.zeros((n + 3, n + 3))
        A[:n, :n] = _phi(np.linalg.norm(xy[:, None] - xy[None], axis=2)) + np.eye(n) * 0.02
        A[:n, n:] = np.c_[np.ones(n), xy]
        A[n:, :n] = A[:n, n:].T
        self.w = np.linalg.solve(A, np.r_[z, 0, 0, 0])
        self.xy = xy
        self.paths = [np.array([[P(u, v, y).x, y] for u, v, y in path]) for path in PATH_PIX]

    def path_distance(self, x, y):
        best = np.full(x.shape, 1e9)
        for path in self.paths:
            for a, b in zip(path[:-1], path[1:]):
                ab = b - a
                t = np.clip(((x - a[0]) * ab[0] + (y - a[1]) * ab[1]) / (ab @ ab), 0, 1)
                best = np.minimum(best, np.hypot(x - a[0] - ab[0] * t, y - a[1] - ab[1] * t))
        return best

    def height(self, x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        shape = x.shape
        q = np.c_[x.ravel(), y.ravel()] / 100.0
        r = np.linalg.norm(q[:, None] - self.xy[None], axis=2)
        n = len(self.xy)
        z = _phi(r) @ self.w[:n] + self.w[n] + q @ self.w[n + 1:]
        z = z.reshape(shape)
        z += 0.55 * np.sin(x / 13.0 + y / 29.0) * np.sin(y / 17.0 - x / 41.0)
        t = np.clip((y - 285.0) / 190.0, 0, 1)
        t = t * t * (3 - 2 * t)
        z = z * (1 - t) + (VALLEY_Z - 0.5) * t
        d = self.path_distance(x, y)
        return z - 0.35 * np.clip(1 - d / 2.0, 0, 1)

    def at(self, x, y):
        return float(self.height(np.array([x]), np.array([y]))[0])


def terrain(land, mats):
    xs = np.r_[np.arange(-800, -150, 9.0), np.arange(-150, 150, 1.25), np.arange(150, 801, 9.0)]
    ys = np.r_[np.arange(-500, -40, 11.0), np.arange(-40, 300, 1.25), np.arange(300, 500, 5.0), 500.0]
    X, Y = np.meshgrid(xs, ys)
    Z = np.vstack([land.height(X[i], Y[i]) for i in range(len(ys))])
    V = np.c_[X.ravel(), Y.ravel(), Z.ravel()]
    nx = len(xs)
    faces = [[j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i]
             for j in range(len(ys) - 1) for i in range(nx - 1)]
    ob = mesh_object("terrain", V.tolist(), faces, mats["ground"], "land", smooth=True)
    d = np.concatenate([land.path_distance(X[i], Y[i]) for i in range(len(ys))])
    mask = np.clip((2.4 - d) / 1.6, 0, 1).astype(np.float32)
    ob.data.attributes.new("path", "FLOAT", "POINT").data.foreach_set("value", mask)


def tuft_mesh(name, mat, rng, blades, height, spread, width):
    """A clump of curved blades."""
    V, F = [], []
    for _ in range(blades):
        a = rng.uniform(0, math.tau)
        base = Vector((rng.gauss(0, spread), rng.gauss(0, spread), 0))
        lean = Vector((math.cos(a), math.sin(a), 0))
        side = Vector((-lean.y, lean.x, 0)) * width * 0.5
        h = height * rng.uniform(0.6, 1.15)
        bend = rng.uniform(0.15, 0.55) * h
        rows = [base + lean * bend * t * t + Vector((0, 0, h * (t - 0.18 * t * t))) for t in (0, 0.55, 1.0)]
        n = len(V)
        V += [rows[0] - side, rows[0] + side, rows[1] - side * 0.75, rows[1] + side * 0.75, rows[2]]
        F += [[n, n + 1, n + 3, n + 2], [n + 2, n + 3, n + 4]]
    ob = mesh_object(name, V, F, mat, "sources")
    return hide_source(ob)


def crops(land, mats, exclude):
    rng = random.Random(11)
    nrng = np.random.default_rng(11)
    pts = []
    k0, k1 = int(-90 / ROW_SPACING), int(335 / ROW_SPACING)
    for k in range(k0, k1):
        t = (k + 0.75) * ROW_SPACING
        half = 45 + 0.45 * max(t, 0)
        step = 0.42 if 0 < t < 135 else 0.7 if t < 220 else 1.1
        x = np.arange(-half, half, step) + nrng.uniform(-0.12, 0.12, len(np.arange(-half, half, step)))
        y = t - 0.10 * x - 4 * np.sin(x / 37.0) + nrng.normal(0, 0.11, len(x))
        keep = land.path_distance(x, y) > 2.3
        for ex, ey, er in exclude:
            keep &= np.hypot(x - ex, y - ey) > er
        x, y = x[keep], y[keep]
        if len(x):
            z = land.height(x, y)
            pts += list(zip(x, y, z))
    groups = [[], [], []]
    for p in pts:
        groups[rng.randrange(3)].append(p)
    for i, g in enumerate(groups):
        src = tuft_mesh(f"rice{i}", mats["crop"], random.Random(20 + i), 22, 0.62, 0.11, 0.045)
        rot = [(rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), rng.uniform(0, math.tau)) for _ in g]
        scl = []
        for p in g:
            s = rng.uniform(0.75, 1.2) * (1.0 if p[1] < 135 else 1.3 if p[1] < 220 else 1.65)
            scl.append((s, s, s * rng.uniform(0.85, 1.15)))
        instancer(f"rice_field{i}", g, rot, scl, src, "land", sway=0.05)


def grass(land, mats):
    rng = random.Random(5)
    nrng = np.random.default_rng(5)
    x = nrng.uniform(-95, 95, 26000)
    y = nrng.uniform(15, 190, 26000)
    for path in land.paths:                       # thick verges beside the tracks
        for a, b in zip(path[:-1], path[1:]):
            n = int(np.linalg.norm(b - a) * 7)
            t = nrng.uniform(0, 1, n)[:, None]
            off = nrng.choice([-1, 1], n)[:, None] * nrng.uniform(1.8, 3.6, n)[:, None]
            d = (b - a) / np.linalg.norm(b - a)
            q = a + (b - a) * t + np.array([-d[1], d[0]]) * off
            x, y = np.r_[x, q[:, 0]], np.r_[y, q[:, 1]]
    keep = land.path_distance(x, y) > 1.5
    x, y = x[keep], y[keep]
    g = list(zip(x, y, land.height(x, y)))
    for i in range(2):
        part = g[i::2]
        src = tuft_mesh(f"grass{i}", mats["grass"], random.Random(40 + i), 30, 0.34, 0.17, 0.035)
        rot = [(0, 0, rng.uniform(0, math.tau)) for _ in part]
        scl = [(s, s, s * rng.uniform(0.7, 1.5)) for s in (rng.uniform(0.6, 1.5) for _ in part)]
        instancer(f"grass_field{i}", part, rot, scl, src, "land", sway=0.07, sway_speed=2.1)


def fence(land, mats):
    b = Builder("fence", "village")
    rng = random.Random(3)
    a, c = P(1185, 2130, 57), P(1680, 2205, 55)
    tops = []
    for i in range(17):
        p = a.lerp(c, i / 16)
        z = land.at(p.x, p.y)
        lean = Vector((rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), 1.15 + rng.uniform(-0.1, 0.15)))
        b.cyl(mats["plank2"], (p.x, p.y, z - 0.2), Vector((p.x, p.y, z)) + lean, 0.075, 0.06, seg=8)
        tops.append(Vector((p.x, p.y, z)) + lean)
    for drop in (0.12, 0.5):
        tube("wire", [t - Vector((0, 0, drop)) for t in tops], 0.012, mats["steel"], "village", 1)
    b.build()
