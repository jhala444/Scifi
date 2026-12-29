"""Valley city, roofscape, mountains and the valley floor."""
import math
import random
import bpy
import numpy as np
from mathutils import Vector, Matrix

from .config import P, M, VALLEY_Z, F, CX, HZ
from .lib import Builder, mesh_object, hide_source, link, instancer

WALLS = ("wall_a", "wall_b", "wall_c")


def block_geometry(b, mats, rng, w, d, h, wall, origin=(0, 0, 0), rich=True):
    """One high-rise: shaft, setback, floor slabs, fins and rooftop plant."""
    o = Vector(origin)
    mw, st, trim = mats[wall], mats["steel"], mats["paint2"]
    main = h * rng.uniform(0.72, 0.9)
    b.box(mw, o + Vector((0, 0, main / 2)), (w, d, main), 0.25)
    uw, ud = w * rng.uniform(0.5, 0.82), d * rng.uniform(0.5, 0.82)
    b.box(mw, o + Vector((0, 0, main + (h - main) / 2)), (uw, ud, h - main), 0.25)
    for z, sw, sd in ((main, w, d), (h, uw, ud)):
        for s in (-1, 1):
            b.box(trim, o + Vector((0, s * sd / 2, z + 0.55)), (sw + 0.5, 0.45, 1.1), 0.1)
            b.box(trim, o + Vector((s * sw / 2, 0, z + 0.55)), (0.45, sd + 0.5, 1.1), 0.1)
    if not rich:
        return
    if rng.random() < 0.5:                       # projecting floor slabs
        z = 7.4
        while z < main - 2:
            b.box(trim, o + Vector((0, 0, z)), (w + 0.7, d + 0.7, 0.28), 0.0)
            z += 7.4
    else:                                        # vertical fins
        n = max(2, int(w / 6.8))
        for i in range(n + 1):
            for s in (-1, 1):
                b.box(trim, o + Vector((-w / 2 + i * w / n, s * (d / 2 + 0.2), main / 2)), (0.5, 0.6, main), 0.0)
    for _ in range(rng.randint(3, 8)):           # rooftop plant
        x, y = rng.uniform(-uw / 2 + 1, uw / 2 - 1), rng.uniform(-ud / 2 + 1, ud / 2 - 1)
        if rng.random() < 0.3:
            b.cyl(trim, o + Vector((x, y, h)), o + Vector((x, y, h + rng.uniform(2.5, 4.5))), rng.uniform(1.2, 2.2), seg=10)
        else:
            s = rng.uniform(1.2, 3.6)
            b.box(mats["recess"], o + Vector((x, y, h + s * 0.35)), (s, s * 0.8, s * 0.7), 0.1)
    if rng.random() < 0.55:
        x, y = rng.uniform(-uw / 3, uw / 3), rng.uniform(-ud / 3, ud / 3)
        ht = rng.uniform(8, 24)
        b.cyl(st, o + Vector((x, y, h)), o + Vector((x, y, h + ht)), 0.35, 0.12, seg=6)
        for k in (0.5, 0.75):
            b.box(st, o + Vector((x, y, h + ht * k)), (2.2, 0.15, 0.15))
    if rng.random() < 0.25:
        c = o + Vector((uw * 0.3, -ud / 2 - 0.8, h - 1.5))
        r = rng.uniform(1.8, 3.2)
        prof = [(r * i / 6, r * 0.22 * ((i / 6) ** 2 - 1)) for i in range(7)]
        b.revolve(mats["paint"], c, (0.3, -1, 0.1), prof, 20)


def _variants(mats, count, make, prefix):
    out = []
    for i in range(count):
        b = Builder(f"{prefix}{i}", "sources")
        size = make(b, random.Random(100 + i), i)
        objs = b.build()
        for ob in objs:
            hide_source(ob)
        out.append(([o.data for o in objs], size))
    return out


def _place(variant, p, yaw, scale):
    for me in variant:
        ob = bpy.data.objects.new("bld", me)
        ob.location, ob.rotation_euler.z, ob.scale = p, yaw, (scale, scale, scale)
        link(ob, "city")


def city(mats):
    rng = random.Random(42)

    def tall(b, r, i):
        w, d, h = r.uniform(16, 34), r.uniform(14, 26), (28, 40, 52, 66, 80, 96)[i % 6] * r.uniform(0.9, 1.1)
        block_geometry(b, mats, r, w, d, h, WALLS[i % 3])
        return (w, d, h)

    towers = _variants(mats, 18, tall, "highrise")

    def low(b, r, i):
        w, d, h = r.uniform(7, 16), r.uniform(6, 12), r.uniform(4, 11)
        b.box(mats[("wall_b", "tin", "wall_c", "plank")[i % 4]], (0, 0, h / 2), (w, d, h), 0.15)
        roof = mats[("roof_red", "tin", "recess", "thatch", "tin")[i % 5]]
        for _ in range(3):                      # sheds, tanks and patches on the roof line
            px, pz = r.uniform(-w / 2, w / 2), h + d * 0.2
            b.box(mats[r.choice(("recess", "tin", "plank2"))], (px, r.uniform(-d / 3, d / 3), pz), (1.4, 1.2, 0.9), 0.1)
        b.box(mats["plank2"], (r.uniform(-w / 3, w / 3), -d / 2 - 1.1, h * 0.55), (w * 0.4, 2.2, 0.14), 0.02)
        for s in (-1, 1):
            rot = Matrix.Rotation(-s * 0.42, 3, "X")
            b.box(roof, (0, s * d * 0.25, h + d * 0.11), (w + 0.8, d * 0.57, 0.3), 0.05, rot)
        return (w, d, h)

    lows = _variants(mats, 9, low, "lowrise")

    # skyline: denser and taller towards the right of the frame
    taken = []
    for _ in range(5200):
        if len(taken) >= 520:
            break
        y = rng.uniform(820, 2600)
        u = rng.triangular(760, 2500, 1450) if rng.random() < 0.82 else rng.uniform(-900, 760)
        if u < 760:
            y = rng.uniform(1700, 3400)
        x = (u - CX) * y / F
        if (18 < x < 130 and 660 < y < 790) or (-135 < x < -25 and 1110 < y < 1230):
            continue
        if any(abs(x - a) < 24 and abs(y - b_) < 22 for a, b_ in taken):
            continue
        boost = 1.0 if u > 1150 else 0.62
        choices = towers[:] if boost == 1.0 else [t for t in towers if t[1][2] < 75]
        meshes, size = choices[rng.randrange(len(choices))]
        scale = rng.uniform(0.75, 1.15) * (1.0 if y < 1500 else 1.2)
        _place(meshes, (x, y, VALLEY_Z), rng.uniform(-0.25, 0.25), scale)
        taken.append((x, y))
    for _ in range(1500):                        # low roofs on the valley floor
        y = rng.uniform(500, 1100)
        x = rng.uniform(-160, 560) if rng.random() < 0.85 else rng.uniform(-700, 900)
        if x < 40 and y < 760:
            continue
        if (15 < x < 135 and 690 < y < 780):
            continue
        meshes, _ = lows[rng.randrange(len(lows))]
        _place(meshes, (x, y, VALLEY_Z), rng.uniform(-0.6, 0.6), rng.uniform(0.7, 1.1))
    for _ in range(420):                         # hamlets behind and beside the viewpoint
        y = rng.uniform(420, 700)
        x = rng.uniform(-900, -120)
        meshes, _ = lows[rng.randrange(len(lows))]
        _place(meshes, (x, y, VALLEY_Z), rng.uniform(-1, 1), rng.uniform(0.7, 1.0))

    # landmark blocks measured from the painting: (u_left, u_right, v_top, depth)
    b = Builder("landmarks", "city")
    marks = [(1188, 1262, 1562, 900), (1262, 1336, 1540, 930), (1140, 1190, 1665, 860), (865, 950, 1655, 870),
             (780, 866, 1697, 880), (952, 1040, 1632, 960), (1392, 1482, 1570, 820), (1566, 1665, 1520, 760),
             (1600, 1700, 1590, 690), (1336, 1396, 1612, 1100), (1474, 1540, 1540, 1250), (1045, 1180, 1668, 800)]
    for i, (u0, u1, v0, y) in enumerate(marks):
        x = (u0 + u1 - 2 * CX) * 0.5 * y / F
        w, top = M(u1 - u0, y), (HZ - v0) * y / F
        block_geometry(b, mats, random.Random(200 + i), w, w * 0.8, top - VALLEY_Z, WALLS[i % 3], (x, y, VALLEY_Z))
    # the relay block with its own dish cluster
    y = 640.0
    x = M(1535 - CX, y)
    top = (HZ - 1642) * y / F
    block_geometry(b, mats, random.Random(9), M(80, y), 16, top - VALLEY_Z, "wall_c", (x, y, VALLEY_Z), False)
    for u, v, r in ((1514, 1656, 21), (1546, 1680, 23), (1514, 1692, 20)):
        c = Vector((M(u - CX, y), y - 9.5, (HZ - v) * y / F))
        R = M(r, y)
        prof = [(R * i / 8, R * 0.22 * ((i / 8) ** 2 - 1)) for i in range(9)]
        b.revolve(mats["paint"], c, (0.25, -1, 0.05), prof, 32)
        rim = [(R + 0.22 * math.cos(a), 0.22 * math.sin(a)) for a in (math.tau * k / 8 for k in range(9))]
        b.revolve(mats["paint"], c, (0.25, -1, 0.05), rim, 32)
    b.build()


def valley(mats, cluster):
    """The plain that everything beyond the terraces stands on, with its groves."""
    z = VALLEY_Z - 1.2
    mesh_object("plain", [(-16000, -3000, z), (16000, -3000, z), (16000, 17000, z), (-16000, 17000, z)],
                [[0, 1, 2, 3]], mats["valley"], "land")
    rng = np.random.default_rng(77)
    centres = np.c_[rng.uniform(-900, 900, 420), rng.uniform(380, 1700, 420)]
    pts, rot, scl = [], [], []
    for cx, cy in centres:
        for _ in range(int(rng.integers(5, 28))):
            x, y = cx + rng.normal(0, 16), cy + rng.normal(0, 9)
            s = rng.uniform(2.2, 5.0)
            pts.append((x, y, VALLEY_Z + s * 0.45))
            rot.append((0.0, 0.0, rng.uniform(0, math.tau)))
            scl.append((s, s, s * rng.uniform(0.7, 1.2)))
    instancer("valley_groves", pts, rot, scl, cluster, "land")


# ridge lines read from the painting (u, v)
RIDGES = [
    (2600, [(-1500, 1540), (-300, 1470), (60, 1505), (330, 1570), (640, 1525), (900, 1575), (1250, 1545), (1700, 1480), (3200, 1520)]),
    (4600, [(-1500, 1420), (-200, 1330), (75, 1228), (200, 1335), (330, 1425), (600, 1390), (850, 1470), (1200, 1420), (1500, 1350), (1900, 1300), (3200, 1400)]),
    (8000, [(-1500, 1300), (-100, 1330), (200, 1420), (480, 1250), (700, 1150), (980, 1280), (1300, 1310), (1600, 1285), (3200, 1200)]),
]


def mountains(mats):
    rng = np.random.default_rng(4)

    def fbm(x, scale, octaves, seed):
        out = np.zeros_like(x)
        amp = 1.0
        for k in range(octaves):
            ph = np.random.default_rng(seed + k).uniform(0, 100)
            f = (2.03 ** k) / scale
            out += amp * (np.sin(x * f + ph) * 0.6 + np.sin(x * f * 1.71 + ph * 2.3) * 0.4)
            amp *= 0.52
        return out

    for li, (y, line) in enumerate(RIDGES):
        us = np.array([p[0] for p in line], float)
        vs = np.array([p[1] for p in line], float)
        xs = np.linspace(-y * 1.7, y * 1.7, 520)
        u = xs * F / y + CX
        ridge = (HZ - np.interp(u, us, vs)) * y / F
        ridge += fbm(xs, y * 0.06, 6, 30 + li) * y * 0.008
        rows = 34
        V = []
        for j in range(rows):
            t = j / (rows - 1)                    # 0 at the front foot, 1 just behind the ridge
            yy = y - 0.28 * y + 0.30 * y * t
            prof = math.sin(min(t / 0.94, 1.0) * math.pi / 2) ** 1.5 if t <= 0.94 else 0.88
            z = VALLEY_Z - 2 + (ridge - VALLEY_Z) * prof
            gully = fbm(xs + yy * 0.6, y * 0.022, 5, 60 + li) * y * 0.012 * math.sin(math.pi * min(t, 0.93))
            for x, zz, g in zip(xs, z, gully):
                V.append((x, yy + g * 1.5, zz + g))
        n = len(xs)
        faces = [[j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i]
                 for j in range(rows - 1) for i in range(n - 1)]
        mesh_object(f"range{li}", V, faces, mats["mountain"], "land", smooth=True)
