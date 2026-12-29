"""Trees and shrubs: real leaf geometry, instanced."""
import math
import random
import bpy
from mathutils import Vector, Matrix

from .lib import Builder, mesh_object, hide_source, link


def leaf_cluster(name, mat, seed, leaves=420, size=0.13):
    rng = random.Random(seed)
    V, F = [], []
    for _ in range(leaves):
        while True:
            p = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
            if p.length <= 1:
                break
        p *= 0.45 + 0.55 * rng.random() ** 0.35 / max(p.length, 0.35) * p.length
        p.z *= 0.72
        u = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.5, 0.5))).normalized()
        w = u.orthogonal().normalized()
        w.rotate(Matrix.Rotation(rng.uniform(0, math.tau), 3, u))
        s = size * rng.uniform(0.7, 1.3)
        n = len(V)
        V += [p - u * s, p + w * s * 0.46 + u.cross(w) * s * 0.14, p + u * s * 1.1, p - w * s * 0.46 + u.cross(w) * s * 0.14]
        F.append([n, n + 1, n + 2, n + 3])
    return hide_source(mesh_object(name, V, F, mat, "sources"))


class Forest:
    def __init__(self, mats):
        self.mats = mats
        self.clusters = [leaf_cluster(f"leaves{i}", mats["leaf"], 50 + i) for i in range(4)]
        self.trunks = Builder("trunks", "trees")
        self.crowns = []                       # (object, base rotation, phase)
        self.rng = random.Random(21)

    def puff(self, p, r, sway=True):
        rng = self.rng
        src = self.clusters[rng.randrange(4)]
        ob = bpy.data.objects.new("puff", src.data)
        ob.location = p
        ob.scale = (r, r, r * rng.uniform(0.8, 1.1))
        ob.rotation_euler = (rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(0, math.tau))
        link(ob, "trees")
        if sway:
            self.crowns.append((ob, ob.rotation_euler.copy(), rng.uniform(0, math.tau)))

    def tree(self, base, height, radius, puffs=24):
        rng = self.rng
        base = Vector(base)
        bark = self.mats["bark"]
        top = base + Vector((rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), height * 0.72))
        mid = base.lerp(top, 0.5) + Vector((rng.uniform(-0.4, 0.4), 0, 0))
        r0 = max(0.12, height * 0.022)
        self.trunks.cyl(bark, base - Vector((0, 0, 0.6)), mid, r0, r0 * 0.7, seg=10)
        self.trunks.cyl(bark, mid, top, r0 * 0.7, r0 * 0.3, seg=9)
        centre = base + Vector((0, 0, height * 0.68))
        for i in range(puffs):
            a = rng.uniform(0, math.tau)
            z = rng.uniform(-1, 1)
            rr = math.sqrt(max(0, 1 - z * z)) * rng.uniform(0.35, 1.0)
            p = centre + Vector((math.cos(a) * rr * radius, math.sin(a) * rr * radius, z * height * 0.30))
            self.puff(p, radius * rng.uniform(0.28, 0.46))
            if i % 3 == 0:
                start = base.lerp(top, rng.uniform(0.4, 0.95))
                self.trunks.cyl(bark, start, p, r0 * 0.28, r0 * 0.08, seg=6)

    def shrub(self, p, r):
        for _ in range(3):
            off = Vector((self.rng.uniform(-r, r), self.rng.uniform(-r, r), r * 0.25))
            self.puff(Vector(p) + off * 0.8, r * self.rng.uniform(0.6, 1.0), sway=False)

    def finish(self):
        self.trunks.build()

    def animate(self, t):
        for ob, rot, ph in self.crowns:
            ob.rotation_euler = (rot.x + 0.035 * math.sin(t * 1.5 + ph),
                                 rot.y + 0.028 * math.sin(t * 1.1 + ph * 1.7), rot.z)


def plant(forest, land):
    rng = random.Random(8)

    def ground(x, y):
        return (x, y, land.at(x, y))

    # the big dark tree on the left edge of the painting, and its neighbour
    forest.tree(ground(-16.6, 58), 14.6, 3.5, 70)
    forest.tree(ground(-12.6, 54), 7.5, 2.6, 34)
    forest.tree(ground(-22, 66), 9.0, 3.0, 36)
    # groves measured from the painting: (u, depth, height, count)
    for u, y, h, n in ((300, 262, 11, 3), (355, 272, 9, 2), (250, 268, 6, 3), (725, 250, 7.5, 3),
                       (885, 238, 4.5, 3), (1280, 236, 6.5, 3), (1370, 232, 6, 3), (90, 270, 5, 3)):
        for i in range(n):
            x = (u - 826) * y / 2600 + i * h * 0.45 - h * 0.4
            forest.tree(ground(x, y + rng.uniform(-6, 6)), h * rng.uniform(0.75, 1.1), h * 0.3, 16)
    for _ in range(90):                          # tree lines further out and behind the camera
        side = rng.choice((-1, 1))
        x, y = side * rng.uniform(95, 320), rng.uniform(-150, 330)
        h = rng.uniform(5, 11)
        forest.tree(ground(x, y), h, h * 0.32, 11)
    # hedgerows along the main track
    for path in land.paths:
        for a, b in zip(path[:-1], path[1:]):
            seg = b - a
            length = math.hypot(*seg)
            for _ in range(int(length / 2.6)):
                t = rng.random()
                q = a + seg * t
                off = rng.choice((-1, 1)) * rng.uniform(2.8, 4.2)
                x, y = q[0] - seg[1] / length * off, q[1] + seg[0] / length * off
                if y > 62:
                    forest.shrub(ground(x, y), rng.uniform(0.35, 0.95))
    for _ in range(150):                         # low scrub along the bottom of the frame
        x, y = rng.uniform(-22, 24), rng.uniform(40, 58)
        if abs(x - 1.5) > 5 and not (x > 6 and y > 50):
            forest.shrub(ground(x, y), rng.uniform(0.25, 0.7))
    forest.finish()
