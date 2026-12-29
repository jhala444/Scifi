"""Farm houses built plank by plank, and the farmers working the fields."""
import math
import random
import bpy
from mathutils import Vector, Matrix

from .config import P, M, CX, F
from .lib import Builder, link


def house(b, mats, rng, origin, yaw, w, d, wall, roof, kind="thatch", porch=0.0, fine=True, fuzz=0):
    """Gabled timber house. Ridge runs along local X; the front faces local -Y."""
    R = Matrix.Rotation(yaw, 3, "Z")
    o = Vector(origin)

    def box(mat, c, size, bevel=0.015, rot=None):
        b.box(mats[mat], o + R @ Vector(c), size, bevel, R @ rot if rot is not None else R)

    box("dark", (0, 0, wall / 2), (w - 0.25, d - 0.25, wall), 0)
    pw = 0.24 if fine else 0.6
    for axis, length, offset in (("x", w, -d / 2), ("x", w, d / 2), ("y", d, -w / 2), ("y", d, w / 2)):
        n = int(length / pw)
        for i in range(n):
            u = -length / 2 + (i + 0.5) * length / n
            hh = wall + rng.uniform(-0.1, 0.06)
            mat = "plank" if rng.random() < 0.6 else "plank2"
            size = (length / n - 0.022, 0.07, hh)
            c = (u, offset + rng.uniform(-0.012, 0.012), hh / 2)
            if axis == "y":
                size, c = (size[1], size[0], size[2]), (offset + rng.uniform(-0.012, 0.012), u, hh / 2)
            box(mat, c, size)
        rail = (length + 0.1, 0.12, 0.14) if axis == "x" else (0.12, length + 0.1, 0.14)
        for z in (0.25, wall * 0.62, wall):
            box("plank2", (0, offset * 1.012, z) if axis == "x" else (offset * 1.012, 0, z), rail)
    for x in (-w / 2, -w / 6, w / 6, w / 2):
        for y in (-d / 2 - 0.05, d / 2 + 0.05):
            box("plank2", (x, y, wall / 2), (0.17, 0.17, wall), 0.03)
    box("dark", (-w * 0.12, -d / 2 - 0.03, 1.0), (1.0, 0.07, 2.0))
    for x in (w * 0.22, -w * 0.34):
        box("dark", (x, -d / 2 - 0.05, wall * 0.62), (0.8, 0.07, 0.6))
        box("plank", (x, -d / 2 - 0.09, wall * 0.62), (0.07, 0.05, 0.64))
        box("plank", (x, -d / 2 - 0.09, wall * 0.62 - 0.34), (0.95, 0.12, 0.07))
    # gable ends
    half = d / 2 + 0.45
    slope = math.atan2(roof, half)
    for sx in (-w / 2, w / 2):
        n = int(d / pw)
        for i in range(n):
            y = -d / 2 + (i + 0.5) * d / n
            hh = max(0.05, roof * (1 - abs(y) / half) - 0.05)
            box("plank", (sx, y, wall + hh / 2), (0.07, d / n - 0.02, hh))
    # roof: two layers of individual bundles (thatch) or ribbed sheets (tin)
    length = math.hypot(half, roof)
    sw = (0.065 if kind == "thatch" else 0.2) if fine else 0.4
    n = int((w + 0.9) / sw)
    for side in (-1, 1):
        rot = Matrix.Rotation(-side * slope, 3, "X")
        normal = rot @ Vector((0, 0, 1))
        down = rot @ Vector((0, side, 0))
        mid = Vector((0, side * half / 2, wall + roof / 2))
        box("plank2", tuple(mid - normal * 0.05), (w + 0.7, length, 0.06), 0, rot)
        for i in range(n):
            x = -(w + 0.9) / 2 + (i + 0.5) * (w + 0.9) / n
            if kind == "thatch":
                for k, (start, frac) in enumerate(((0.0, 0.48), (0.30, 0.46), (0.60, 0.45))):
                    ln = length * frac * rng.uniform(0.84, 1.20)
                    c = mid + down * (-length / 2 + length * start + ln / 2) + Vector((x + rng.uniform(-0.03, 0.03), 0, 0))
                    c += normal * (0.05 + 0.05 * (2 - k) + rng.uniform(-0.03, 0.05))
                    box("thatch", tuple(c), (sw * rng.uniform(0.8, 1.5), ln, rng.uniform(0.025, 0.07)), 0.008, rot)
            else:
                c = mid + Vector((x, 0, 0)) + normal * (0.06 + (0.05 if i % 2 else 0.0))
                box("tin", tuple(c + down * rng.uniform(-0.07, 0.07)), (sw * 1.04, length * 1.02, 0.035), 0.01, rot)
    if fuzz:                                    # loose straw breaks up the roof surface
        def strand(c, along, lift, ln):
            side_v = Vector((0.0045, 0, 0))
            tip = c + along * ln + lift
            pts = [o + R @ p for p in (c - side_v, c + side_v, tip + side_v * 0.3, tip - side_v * 0.3)]
            b.faces(mats["straw" if rng.random() < 0.3 else "thatch"], pts, [[0, 1, 2, 3]])

        for side in (-1, 1):
            rot = Matrix.Rotation(-side * slope, 3, "X")
            normal = rot @ Vector((0, 0, 1))
            down = rot @ Vector((0, side, 0))
            mid = Vector((0, side * half / 2, wall + roof / 2))
            for _ in range(fuzz):
                x = rng.uniform(-(w + 0.9) / 2, (w + 0.9) / 2)
                run = rng.uniform(-length / 2, length / 2 - 0.05)
                c = mid + down * run + Vector((x, 0, 0)) + normal * rng.uniform(0.13, 0.2)
                along = (down + Vector((rng.uniform(-0.22, 0.22), 0, 0))).normalized()
                strand(c, along, normal * rng.uniform(-0.02, 0.07), rng.uniform(0.18, 0.46))
            for _ in range(fuzz // 6):          # ragged fringe along the eaves
                x = rng.uniform(-(w + 0.9) / 2, (w + 0.9) / 2)
                c = mid + down * (length / 2) + Vector((x, 0, 0)) + normal * rng.uniform(0.05, 0.17)
                strand(c, down, Vector((0, 0, -rng.uniform(0.02, 0.14))), rng.uniform(0.08, 0.3))
        if porch:
            for _ in range(fuzz // 2):
                x = rng.uniform(-w / 2 - porch, -w / 2)
                y = rng.uniform(-d / 2 - 0.45, d / 2 + 0.2)
                c = Vector((x, y, wall * 0.98 + (y + 0.1) * math.tan(0.20) + 0.07))
                strand(c, Vector((rng.uniform(-0.2, 0.2), -1, -0.2)).normalized(),
                       Vector((0, 0, rng.uniform(-0.01, 0.06))), rng.uniform(0.15, 0.4))
    ridge = "thatch" if kind == "thatch" else "tin"
    box(ridge, (0, 0, wall + roof + 0.12), (w + 1.0, 0.42, 0.20), 0.09)
    for sx in (-(w + 0.8) / 2, (w + 0.8) / 2):
        for side in (-1, 1):
            rot = Matrix.Rotation(-side * slope, 3, "X")
            box("plank2", (sx, side * half / 2, wall + roof / 2 + 0.08), (0.11, length, 0.11), 0.02, rot)
    if porch:                                   # open lean-to on the left end
        cx = -w / 2 - porch / 2
        rot = Matrix.Rotation(0.20, 3, "X")
        n = int(porch / sw)
        for i in range(n):
            x = -w / 2 - (i + 0.5) * porch / n
            box("thatch", (x, -0.1, wall * 0.98 + rng.uniform(-0.02, 0.03)),
                (porch / n * 1.12, d + 0.7 + rng.uniform(-0.15, 0.15), 0.08), 0.015, rot)
        for x in (-w / 2 - porch + 0.15, cx, -w / 2 - 0.2):
            for y in (-d / 2 - 0.2, d / 2):
                box("plank2", (x, y, wall * 0.45), (0.12, 0.12, wall * 0.92), 0.02)
        box("plank", (cx, -d / 2 - 0.2, 0.95), (porch - 0.2, 0.08, 0.1))
        for i in range(5):                      # baskets and crates under the roof
            box("straw", (cx + rng.uniform(-1.3, 1.3), rng.uniform(-d / 3, d / 4), 0.3),
                (0.55, 0.5, rng.uniform(0.35, 0.6)), 0.14)


# name, u_centre, v_base, depth, width_px, roof kind
HUTS = [(55, 1738, 268, 120, "thatch"), (185, 1736, 290, 90, "thatch"), (432, 1757, 262, 80, "thatch"),
        (462, 1762, 252, 55, "tin"), (545, 1782, 236, 105, "thatch"), (628, 1790, 240, 112, "thatch"),
        (806, 1800, 246, 96, "thatch"), (286, 1884, 172, 185, "tin"), (362, 1884, 168, 55, "thatch")]


def build(land, mats):
    rng = random.Random(14)
    b = Builder("houses", "village")
    exclude = []
    z = land.at(13.4, 62.5)
    house(b, mats, rng, (16.9, 63.0, z - 0.05), math.radians(-6), 8.6, 5.6, 2.7, 3.0, "thatch", porch=4.6, fuzz=5200)
    exclude.append((14.0, 63.0, 9.0))
    for u, v, y, wpx, kind in HUTS:
        x = (u - CX) * y / F
        w = M(wpx, y)
        house(b, mats, rng, (x, y, land.at(x, y) - 0.15), rng.uniform(-0.35, 0.35), w, max(3.6, w * 0.55),
              2.4, max(1.7, w * 0.24), kind, fine=y < 200)
        exclude.append((x, y, w * 0.75))
    for x, y in ((-120, 210), (135, 195), (175, 260), (-160, 60), (120, 90), (-105, -40), (98, -70)):
        house(b, mats, rng, (x, y, land.at(x, y) - 0.15), rng.uniform(-1, 1), rng.uniform(6, 9), 4.5, 2.4, 2.0,
              rng.choice(("thatch", "tin")), fine=False)
        exclude.append((x, y, 7.0))
    b.build()
    return exclude


# ---------------------------------------------------------------- farmers
FARMERS = [(1245, 2140, 60), (455, 1872, 150), (690, 1850, 172), (800, 1828, 228), (826, 1833, 232),
           (880, 1856, 180), (912, 1861, 182), (1000, 1840, 228), (1050, 1851, 200), (1188, 1898, 150)]


def _part(name, mats, parent, offset, fill):
    b = Builder(name, "farmers")
    fill(b, mats)
    for ob in b.build():
        ob.data.shade_smooth()
        ob.parent = parent
    pivot = parent
    return pivot


def _empty(name, parent, loc):
    e = bpy.data.objects.new(name, None)
    link(e, "farmers")
    e.parent = parent
    e.location = loc
    return e


def _limb(b, mat, p0, p1, r0, r1):
    b.cyl(mat, p0, p1, r0, r1, seg=14, caps=False)
    for p, r in ((Vector(p0), r0), (Vector(p1), r1)):
        prof = [(r * math.sin(a), -r * math.cos(a)) for a in (math.pi * i / 8 for i in range(9))]
        b.revolve(mat, p, (0, 0, 1), prof, 14)


class Farmer:
    """Stooped figure; local +X is the direction it works towards."""

    def __init__(self, i, mats, loc, yaw, phase):
        self.phase = phase
        root = _empty(f"farmer{i}", None, loc)
        root.rotation_euler.z = yaw
        hip = 0.82

        def legs(b, m):
            for s, fwd in ((-0.13, 0.14), (0.13, -0.10)):
                knee = (fwd + 0.10, s, 0.45)
                _limb(b, m["trouser"], (0, s * 0.8, hip), knee, 0.095, 0.072)
                _limb(b, m["trouser"], knee, (fwd, s, 0.08), 0.07, 0.05)
                b.box(m["dark"], (fwd + 0.06, s, 0.04), (0.27, 0.12, 0.08), 0.035)

        _part(f"legs{i}", mats, root, (0, 0, 0), legs)
        self.torso = _empty(f"torso{i}", root, (0, 0, hip))

        def body(b, m):
            _limb(b, m["shirt"], (0, 0, 0.02), (0.02, 0, 0.30), 0.15, 0.165)
            _limb(b, m["shirt"], (0.02, 0, 0.30), (0.02, 0, 0.50), 0.165, 0.145)
            _limb(b, m["shirt"], (0.02, -0.17, 0.48), (0.02, 0.17, 0.48), 0.085, 0.085)
            _limb(b, m["skin"], (0.03, 0, 0.55), (0.09, 0, 0.68), 0.052, 0.085)
            hat = [(0.33, 0.66), (0.30, 0.70), (0.16, 0.79), (0.02, 0.86)]
            b.revolve(m["straw"], (0.10, 0, 0.02), (0.25, 0, 1), hat, 28)
            b.revolve(m["straw"], (0.10, 0, 0.02), (0.25, 0, 1), [(0.02, 0.73), (0.33, 0.66)], 28)

        _part(f"body{i}", mats, self.torso, (0, 0, 0), body)
        self.arms = []
        for s in (-0.19, 0.19):
            shoulder = _empty(f"sh{i}", self.torso, (0.02, s, 0.46))

            def arm(b, m, s=s):
                _limb(b, m["shirt"], (0, 0, 0), (0.10, s * 0.15, -0.27), 0.066, 0.05)
                _limb(b, m["skin"], (0.10, s * 0.15, -0.27), (0.24, -s * 0.2, -0.50), 0.043, 0.032)
                _limb(b, m["skin"], (0.24, -s * 0.2, -0.50), (0.27, -s * 0.25, -0.57), 0.042, 0.025)

            _part(f"arm{i}{s}", mats, shoulder, (0, 0, 0), arm)
            self.arms.append(shoulder)

    def animate(self, t):
        a = t * 1.7 + self.phase
        self.torso.rotation_euler.y = 0.82 + 0.16 * math.sin(a)
        for k, arm in enumerate(self.arms):
            arm.rotation_euler.y = -0.62 - 0.30 * math.sin(a * 2 + k * 2.4)


def farmers(land, mats):
    rng = random.Random(31)
    out = []
    for i, (u, v, y) in enumerate(FARMERS):
        x = (u - CX) * y / F
        yaw = math.radians(200) if i == 0 else rng.uniform(0, math.tau)
        out.append(Farmer(i, mats, (x, y, land.at(x, y)), yaw, rng.uniform(0, 6)))
    return out
