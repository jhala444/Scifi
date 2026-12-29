"""Towers 07 and 06, measured off the reference and detailed for close-ups."""
import math
import random
import bpy
from mathutils import Vector

from .config import F, CX, HZ, P, M, VALLEY_Z
from .lib import Builder, tube, sag, link


class Tower:
    def __init__(self, name, mats, y, seed):
        self.b = Builder(name, name)
        self.m, self.y, self.name = mats, y, name
        self.rng = random.Random(seed)

    def x(self, u, y=None):
        return (u - CX) * (y or self.y) / F

    def z(self, v, y=None):
        return (HZ - v) * (y or self.y) / F

    def block(self, mat, u0, u1, v0, v1, dy=0.0, depth=30.0, bevel=1.1):
        """Box whose front face covers the pixel rectangle at depth y + dy."""
        y = self.y + dy
        x0, x1, z0, z1 = self.x(u0, y), self.x(u1, y), self.z(v1, y), self.z(v0, y)
        self.b.box(self.m[mat], ((x0 + x1) / 2, y + depth / 2, (z0 + z1) / 2),
                   (x1 - x0, depth, z1 - z0), bevel)
        return x0, x1, z0, z1, y

    def slab(self, mat, u0, u1, v0, v1, dy=0.0, depth=30.0, clean=False):
        x0, x1, z0, z1, y = self.block(mat, u0, u1, v0, v1, dy, depth)
        b, m, rng = self.b, self.m, self.rng
        w, h = x1 - x0, z1 - z0
        cx = (x0 + x1) / 2
        # top and bottom caps
        for z, t in ((z1 + 0.55, 1.1), (z0 - 0.4, 0.8)):
            b.box(m["paint2"], (cx, y + depth / 2, z), (w * 0.94, depth * 0.94, t), 0.25)
        # bolt rows under the top cap and above the bottom edge
        n = max(2, int(w / 2.6))
        for i in range(n):
            bx = x0 + w * (i + 0.5) / n
            for z in (z1 - 1.6, z0 + 1.6):
                b.box(m["steel"], (bx, y - 0.08, z), (0.36, 0.2, 0.36), 0.06)
        # horizontal panel joints, front and both sides
        joints = [z0 + h * f for f in (0.24, 0.52, 0.79)] if h > 30 else [z0 + h * 0.5]
        for z in joints:
            z += rng.uniform(-3, 3)
            if not clean:
                b.box(m["recess"], (cx, y - 0.02, z), (w - 2.4, 0.16, 0.22), 0.03)
            for sx in (x0 - 0.02, x1 + 0.02):
                b.box(m["recess"], (sx, y + depth / 2, z), (0.16, depth - 2.4, 0.22), 0.03)
        # side ribs
        for sx, s in ((x0, -1), (x1, 1)):
            for f in (0.2, 0.45, 0.72):
                b.box(m["paint2"], (sx + s * 0.35, y + depth * f, (z0 + z1) / 2), (0.7, 1.0, h - 5), 0.18)
        if w > 18 and h > 80:                       # fastened edge strips
            for sx in (x0 + 2.2, x1 - 2.2):
                b.box(m["recess"], (sx, y - 0.02, (z0 + z1) / 2), (0.14, 0.14, h - 6), 0.02)
                z = z0 + 4
                while z < z1 - 4:
                    for dx in (-0.55, 0.55):
                        b.box(m["steel"], (sx + dx, y - 0.07, z), (0.2, 0.14, 0.2), 0.04)
                    z += 3.2
        if clean or w < 9 or h < 25:
            return
        # access hatches with handles
        for _ in range(int(h // 55) + 1):
            hw, hh = min(5.0, w * 0.35), rng.uniform(4, 8)
            hx = rng.uniform(x0 + hw, x1 - hw)
            hz = rng.uniform(z0 + hh, z1 - hh)
            b.box(m["paint2"], (hx, y - 0.14, hz), (hw, 0.3, hh), 0.1)
            b.box(m["steel"], (hx + hw * 0.32, y - 0.42, hz), (0.18, 0.2, 1.4), 0.05)
        # louvre vents
        vw = min(7.0, w * 0.5)
        vx = rng.uniform(x0 + vw * 0.7, x1 - vw * 0.7)
        vz = z0 + h * rng.choice((0.1, 0.9))
        b.box(m["recess"], (vx, y - 0.03, vz), (vw, 0.14, 4.6), 0.04)
        for k in range(9):
            b.box(m["paint2"], (vx, y - 0.22, vz - 2.0 + k * 0.5), (vw * 0.94, 0.4, 0.16), 0.04)

    def pipe(self, mat, u, v0, v1, r_px, dy=12.0, flange_every=22.0, seg=18):
        y = self.y + dy
        x, z0, z1, r = self.x(u, y), self.z(v1, y), self.z(v0, y), M(r_px, y)
        self.b.cyl(self.m[mat], (x, y, z0), (x, y, z1), r, seg=seg)
        z = z0 + 4
        while z < z1 - 2:
            self.b.cyl(self.m["steel"], (x, y, z), (x, y, z + 0.9), r * 1.22, seg=seg)
            z += flange_every

    def deck(self, u0, u1, v, dy=-4.0, depth=36.0):
        """Maintenance walkway with 1.1 m guard rails: the scale cue of the tower."""
        y = self.y + dy
        x0, x1, z = self.x(u0, y), self.x(u1, y), self.z(v, y)
        b, st = self.b, self.m["steel"]
        for yy in (y + 1.0, y + depth - 1.0):
            b.box(st, ((x0 + x1) / 2, yy, z), (x1 - x0, 2.0, 0.5), 0.08)
        for xx in (x0 + 1.0, x1 - 1.0):
            b.box(st, (xx, y + depth / 2, z), (2.0, depth - 4, 0.5), 0.08)
        for rail in (0.65, 1.25):
            for yy in (y, y + depth):
                b.box(st, ((x0 + x1) / 2, yy, z + rail), (x1 - x0, 0.09, 0.09))
            for xx in (x0, x1):
                b.box(st, (xx, y + depth / 2, z + rail), (0.09, depth, 0.09))
        for i in range(int((x1 - x0) / 2.2) + 1):
            for yy in (y, y + depth):
                b.box(st, (x0 + i * 2.2, yy, z + 0.65), (0.1, 0.1, 1.3))
        for k in range(int((x1 - x0) / 7) + 1):     # support brackets
            xx = x0 + 3 + k * 7
            if xx < x1 - 2:
                b.cyl(st, (xx, y + 1, z), (xx, y + 7, z - 4.5), 0.22, seg=6)

    def ladder(self, u, v0, v1, dy=-1.0):
        y = self.y + dy
        x, z0, z1 = self.x(u, y), self.z(v1, y), self.z(v0, y)
        st = self.m["steel"]
        for dx in (-0.45, 0.45):
            self.b.box(st, (x + dx, y, (z0 + z1) / 2), (0.1, 0.1, z1 - z0))
        z = z0
        while z < z1:
            self.b.box(st, (x, y, z), (0.9, 0.07, 0.07))
            z += 0.55

    def digit(self, ch, u0, u1, v0, v1, dy):
        y = self.y + dy - 0.2
        def bar(a, b_, c, d):
            x0, x1, z0, z1 = self.x(a, y), self.x(b_, y), self.z(d, y), self.z(c, y)
            self.b.box(self.m["decal"], ((x0 + x1) / 2, y, (z0 + z1) / 2), (x1 - x0, 0.45, z1 - z0), 0.06)
        w, h = u1 - u0, v1 - v0
        side, top = w * 0.21, h * 0.17
        mid = v0 + h / 2
        if ch == "0":
            bar(u0, u1, v0, v0 + top)
            bar(u0, u1, v1 - top, v1)
            bar(u0, u0 + side, v0 + top, v1 - top)
            bar(u1 - side, u1, v0 + top, v1 - top)
        elif ch == "6":
            bar(u0, u1, v0, v0 + top)
            bar(u0, u0 + side, v0 + top, mid - top / 2)
            bar(u0, u0 + side, mid + top / 2, v1 - top)
            bar(u0, u1, mid - top / 2, mid + top / 2)
            bar(u1 - side, u1, mid + top / 2, v1 - top)
            bar(u0, u1, v1 - top, v1)
        elif ch == "7":
            bar(u0, u1, v0, v0 + top * 1.1)
            steps = 40                                   # diagonal stroke
            a = Vector((u1 - side * 0.75, v0 + top))
            b_ = Vector((u0 + side * 1.1, v1))
            pts = [(a.x + (b_.x - a.x) * t, a.y + (b_.y - a.y) * t) for t in (0, 1)]
            V = []
            for uu, vv in (pts[0], pts[1]):
                for off in (-side * 0.72, side * 0.72):
                    V.append((self.x(uu + off, y), y - 0.23, self.z(vv, y)))
            self.b.faces(self.m["decal"], [Vector(p) for p in V], [[0, 2, 3, 1]])

    def dish(self, u, v, r_px, dy, normal=(0.40, -0.90, 0.08)):
        y = self.y + dy
        c = Vector((self.x(u, y), y, self.z(v, y)))
        R = M(r_px, y)
        n = Vector(normal).normalized()
        b, m = self.b, self.m
        prof = [(R * i / 10, R * 0.22 * ((i / 10) ** 2 - 1)) for i in range(11)]
        b.revolve(m["paint"], c, n, prof, 48)
        lip = [(R + 0.55 * math.cos(a), 0.55 * math.sin(a)) for a in
               (math.tau * i / 10 for i in range(11))]
        b.revolve(m["paint"], c, n, lip, 48)
        back = [(R * i / 10, R * 0.22 * ((i / 10) ** 2 - 1) - 0.9 - 2.2 * (1 - (i / 10) ** 2))
                for i in range(10, -1, -1)]
        b.revolve(m["paint2"], c, n, back, 48)
        a = n.orthogonal().normalized()
        bb = n.cross(a)
        feed = c + n * R * 0.42
        for k in range(3):
            t = math.tau * k / 3 + 0.5
            b.cyl(m["steel"], c + (a * math.cos(t) + bb * math.sin(t)) * R * 0.93, feed, 0.16, seg=6)
        b.cyl(m["recess"], feed - n * 0.9, feed + n * 0.5, R * 0.07, seg=12)
        for k in range(12):                              # rim fasteners
            t = math.tau * k / 12
            p = c + (a * math.cos(t) + bb * math.sin(t)) * R * 0.94
            b.cyl(m["steel"], p - n * 0.3, p + n * 0.25, 0.3, seg=8)
        rear = c - n * (R * 0.22 + 3.0)
        b.cyl(m["steel"], rear, rear + Vector((-R * 0.35, 14, 0)), R * 0.12, seg=10)

    def cable(self, a, b_, dy, drop, r, n=1):
        for i in range(n):
            y = self.y + dy + self.rng.uniform(-3, 3)
            p0 = Vector((self.x(a[0] + i * 7, y), y, self.z(a[1], y)))
            p1 = Vector((self.x(b_[0] + i * 6, y), y, self.z(b_[1], y)))
            tube(f"{self.name}_cable", sag(p0, p1, drop + self.rng.uniform(-2, 2),
                 Vector((0, -5, 0))), r, self.m["cable"], self.name)

    def beacon(self, u, v, dy=0.0):
        y = self.y + dy
        c = Vector((self.x(u, y), y, self.z(v, y)))
        self.b.cyl(self.m["steel"], c, c + Vector((0, 0, 1.6)), 0.7, seg=10)
        self.b.cyl(self.m["beacon"], c + Vector((0, 0, 1.6)), c + Vector((0, 0, 2.7)), 0.55, seg=10)

    def whip(self, u, v, length, dy=14.0, r=0.28):
        y = self.y + dy
        c = Vector((self.x(u, y), y, self.z(v, y)))
        self.b.cyl(self.m["steel"], c, c + Vector((0, 0, length)), r, r * 0.35, seg=8)
        for k in (0.3, 0.6, 0.85):
            self.b.box(self.m["steel"], c + Vector((0, 0, length * k)), (2.6, 0.12, 0.12))


def tower_07(mats):
    t = Tower("T07", mats, 700.0, 7)
    S = t.slab
    # upper antenna stack (runs out of the top of the painting)
    S("paint", 857, 934, -350, 440, 0, 34)
    S("recess", 938, 970, -300, 428, 9, 20, True)
    S("paint", 975, 1005, -395, 415, -2, 24, True)
    S("paint", 1008, 1090, -330, 418, 2, 30)
    S("paint", 1093, 1232, -420, 440, -3, 36)
    S("paint2", 1225, 1242, -290, 478, 10, 20, True)
    for u, v, ln in ((880, -352, 40), (990, -397, 62), (1050, -332, 30), (1140, -422, 48), (1205, -422, 24)):
        t.whip(u, v, ln)
    for u, v in ((862, -350), (1100, -420), (1225, -420), (975, -395)):
        t.beacon(u, v, 1)
    # hanging equipment boxes
    t.slab("paint", 857, 916, 475, 620, -4, 18, True)
    t.slab("paint", 1020, 1098, 422, 520, -8, 20, True)
    for u0, u1, v0, v1, dy in ((1115, 1150, 435, 530, -5), (1150, 1240, 432, 500, 2)):
        t.block("paint2", u0, u1, v0, v1, dy, 16, 0.8)
    for u in (875, 898, 1038, 1075, 1128, 1170, 1215):
        t.pipe("steel", u, 440, 480, 6, 6, 99)
    # neck
    t.pipe("paint2", 1036, 430, 665, 21, 14, 24, 28)
    t.pipe("steel", 965, 430, 650, 8, 20, 17)
    t.pipe("steel", 1085, 430, 650, 5, 24, 14)
    t.ladder(1012, 445, 660, 6)
    for a, b_, drop in (((912, 440), (975, 668), 26), ((915, 450), (1000, 668), 20),
                        ((975, 470), (1012, 668), 8), ((1150, 430), (1083, 660), 14),
                        ((1188, 520), (1132, 678), 10), ((1165, 525), (1103, 665), 16),
                        ((1140, 522), (1072, 660), 18)):
        t.cable(a, b_, 2, drop, 0.75)
    t.cable((866, 618), (930, 672), -2, 10, 0.7, 3)
    t.cable((1052, 520), (1080, 640), -4, 7, 0.55, 3)
    # lower module, upper row
    S("paint2", 822, 851, 690, 894, 12, 30, True)
    S("paint", 853, 937, 682, 892, 0, 36)
    S("paint", 944, 1133, 672, 884, -2, 40)
    S("recess", 1136, 1182, 668, 880, 12, 24, True)
    for u in (1140, 1176):
        t.block("paint", u, u + 9, 655, 1000, 4, 8, 0.6)
    S("paint2", 1182, 1250, 640, 1000, 8, 28, True)
    t.block("paint", 1206, 1250, 628, 700, 2, 14)
    # lower module, lower row
    S("paint", 846, 1024, 893, 1432, -4, 40, True)
    S("paint", 1031, 1158, 878, 1056, -3, 38)
    S("paint", 1031, 1160, 1062, 1425, -3, 38)
    S("paint2", 1163, 1302, 998, 1440, 2, 34)
    t.block("paint", 1168, 1262, 1085, 1120, -1, 6, 0.6)
    S("paint2", 823, 843, 900, 1420, 14, 26, True)
    t.digit("0", 890, 965, 1044, 1188, -4)
    t.digit("7", 890, 966, 1213, 1376, -4)
    # walkways and ladders
    t.deck(850, 1248, 668)
    t.deck(840, 1300, 1446, -2)
    t.deck(866, 1232, 447, -1, 34)
    t.ladder(1027, 895, 1440, -1.5)
    for u, v in ((825, 686), (1248, 636), (825, 1446), (1298, 1446)):
        t.beacon(u, v, 4)
    # dish cluster
    for u, v, r, dy, nx in ((1311, 1052, 50, -2, 0.90), (1323, 1172, 88, -14, 0.40),
                            (1216, 1237, 64, -12, 0.20), (1333, 1313, 67, -9, 0.45),
                            (1226, 1347, 47, -10, 0.25)):
        t.dish(u, v, r, dy, (nx, -(1 - nx * nx) ** 0.5, 0.08))
    # stem down to the valley floor
    ground_v = HZ - VALLEY_Z * F / (t.y + 14)
    for u, r, dy in ((927, 9, 6), (1105, 9, 8), (1163, 11, 16), (990, 6, 26), (1062, 7, 20)):
        t.pipe("paint2", u, 1436, ground_v, r, dy, 26)
    t.slab("paint", 990, 1040, 1482, 1590, -6, 30)
    t.slab("paint2", 1044, 1092, 1500, 1590, -2, 26)
    t.slab("paint2", 1000, 1090, 1592, 1660, -4, 34)
    t.block("paint", 915, 1190, 1668, 1700, -2, 46)
    # podium: separate equipment halls with ribs and lit floors, not one blank wall
    for k, (u0, u1, v0, mat, dy) in enumerate(((940, 988, 1712, "wall_c", 2), (992, 1062, 1700, "recess", 12),
                                              (1066, 1150, 1708, "wall_c", -1))):
        t.block(mat, u0, u1, v0, ground_v, dy, 40, 0.8)
        for u in range(u0 + 4, u1, 14):
            t.block("paint2", u, u + 3, v0 + 4, ground_v, dy - 1.2, 1.6, 0.2)
        for v in range(v0 + 26, int(ground_v) - 10, 30):
            t.block("steel", u0 - 2, u1 + 2, v, v + 2, dy - 2.0, 2.4, 0.1)
    for u, r in ((952, 4), (1028, 7), (1046, 5), (1138, 4)):
        t.pipe("steel", u, 1700, ground_v, r, -4, 18, 12)
    t.deck(915, 1190, 1667, -6, 50)
    t.ladder(940, 1440, 1668, 4)
    for u, v, r in ((1040, 1603, 22), (1066, 1619, 24), (1140, 1600, 9)):
        t.dish(u, v, r, -5)
    for k in range(5):
        t.cable((852 + k * 24, 1434), (940 + k * 18, 1490 + k * 6), -1, 9 + 2 * k, 0.5)
    t.cable((1140, 1442), (1120, 1520), 26, 3, 0.55, 3)
    t.b.build()
    return cradle(t)


def cradle(t):
    """A hanging work platform with two people, creeping down the face."""
    y = t.y - 7.0
    x0, x1, z = t.x(971, y), t.x(1008, y), t.z(1262, y)
    m = t.m
    b = Builder("cradle", "T07")
    cx, w = (x0 + x1) / 2, x1 - x0
    b.box(m["steel"], (cx, y, z), (w, 1.5, 0.22), 0.05)
    for h in (0.6, 1.15):
        for yy in (y - 0.75, y + 0.75):
            b.box(m["steel"], (cx, yy, z + h), (w, 0.07, 0.07))
    for i in range(8):
        b.box(m["steel"], (x0 + i * w / 7, y - 0.75, z + 0.57), (0.07, 0.07, 1.15))
    for px, lean in ((x0 + w * 0.3, 0.0), (x0 + w * 0.68, 0.18)):
        for s in (-0.16, 0.16):
            b.cyl(m["trouser"], (px + s, y, z + 0.1), (px + s * 0.8, y, z + 0.95), 0.13, seg=8)
        b.cyl(m["roof_red"], (px, y, z + 0.9), (px + lean, y, z + 1.6), 0.27, 0.3, seg=10)
        b.cyl(m["skin"], (px + lean, y, z + 1.62), (px + lean, y, z + 1.9), 0.15, seg=10)
        b.cyl(m["straw"], (px + lean, y, z + 1.86), (px + lean, y, z + 2.05), 0.21, 0.12, seg=12)
    for xx in (x0 + 0.3, x1 - 0.3):
        b.cyl(m["cable"], (xx, y, z + 1.15), (xx, y, t.z(893, y) + 1.0), 0.07, seg=6)
    root = bpy.data.objects.new("cradle_root", None)
    link(root, "T07")
    for ob in b.build():
        ob.parent = root
    return root


def tower_06(mats):
    t = Tower("T06", mats, 1150.0, 6)
    S = t.slab
    S("paint", 546, 586, 966, 1280, 0, 30, True)
    S("paint2", 589, 625, 983, 1284, 14, 24, True)
    S("paint", 628, 714, 957, 1275, -3, 40)
    S("paint2", 716, 728, 973, 1277, 8, 22, True)
    for u, v, ln in ((560, 965, 26), (660, 955, 40), (700, 955, 18)):
        t.whip(u, v, ln)
    t.beacon(550, 964)
    t.beacon(712, 955)
    for u, r in ((590, 4), (603, 9), (618, 3)):
        t.pipe("steel", u, 1270, 1340, r, 16, 99)
    for k in range(5):
        t.cable((550 + k * 12, 1278), (585 + k * 8, 1320), 0, 7, 0.55)
        t.cable((716 - k * 12, 1274), (680 - k * 9, 1308), 0, 7, 0.55)
    S("paint2", 540, 548, 1345, 1660, 14, 26, True)
    S("paint", 546, 614, 1328, 1658, 0, 36)
    S("paint", 626, 662, 1303, 1668, 12, 30, True)
    S("paint", 663, 743, 1304, 1674, -4, 40, True)
    t.digit("0", 690, 722, 1490, 1560, -4)
    t.digit("6", 690, 722, 1574, 1646, -4)
    t.deck(542, 745, 1304, 0, 40)
    t.deck(542, 745, 1678, -6, 46)
    for u, v, r in ((736, 1340, 16), (738, 1376, 12)):
        t.dish(u, v, r, -8)
    ground_v = HZ - VALLEY_Z * F / (t.y + 20)
    for u0, u1 in ((568, 601), (614, 651), (658, 681), (697, 719)):
        t.block("paint2", u0, u1, 1678, ground_v, 6, 26, 1.0)
    t.block("paint", 555, 750, 1722, ground_v, -2, 48)
    t.b.build()
