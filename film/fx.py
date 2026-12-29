"""Things that move in the air: steam, flying craft and birds."""
import math
import random
import bpy
import bmesh
from mathutils import Vector

from .config import P, FPS
from .lib import Builder, mesh_object, link
from .materials import NT


def _icosphere(name, coll, mat, subdiv=2):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    return link(bpy.data.objects.new(name, me), coll)


def steam_material(name, density, seed, drift_nodes):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    t = NT(m.node_tree)
    co = t.n("ShaderNodeTexCoord").outputs["Object"]
    drift = t.n("ShaderNodeValue")
    drift_nodes.append(drift)
    moved = t.vmath("ADD", t.vmath("MULTIPLY", co, (1.7, 1.7, 3.2)), t.combine(seed, 0.0, t.math("MULTIPLY", drift.outputs[0], -1.0)))
    puff = t.noise(moved, 1.35, 6, 0.62)
    x, y, z = t.xyz(co)
    # narrow at the source, wide at the top
    width = t.math("ADD", 0.62, t.math("MULTIPLY", z, 0.36))
    radial = t.math("DIVIDE", t.vmath("LENGTH", t.combine(x, y, 0.0)), width)
    fall = t.math("ADD", t.math("MULTIPLY", radial, 0.30), t.math("MULTIPLY", t.math("POWER", t.math("ABSOLUTE", z), 3.0), 0.22))
    d = t.math("SUBTRACT", t.math("SUBTRACT", puff, fall), 0.24)
    d = t.math("MULTIPLY", t.math("MAXIMUM", d, 0.0), density * 13.0)
    vol = t.n("ShaderNodeVolumePrincipled")
    t.put(vol.inputs["Color"], (0.93, 0.93, 0.92, 1))
    t.put(vol.inputs["Density"], d)
    t.put(vol.inputs["Anisotropy"], 0.25)
    # stands in for the multiple scattering that makes real steam bright
    t.put(vol.inputs["Emission Color"], (0.56, 0.62, 0.66, 1))
    t.put(vol.inputs["Emission Strength"], t.math("MULTIPLY", d, 0.55))
    out = t.n("ShaderNodeOutputMaterial")
    t.put(out.inputs["Volume"], vol.outputs[0])
    m.cycles.emission_sampling = "NONE"
    return m


def plume(name, base, top, radius, density, seed, drift_nodes):
    base, top = Vector(base), Vector(top)
    ob = _icosphere(name, "fx", steam_material(name, density, seed, drift_nodes))
    axis = top - base
    ob.location = (base + top) / 2
    ob.scale = (radius, radius, axis.length / 2 * 1.1)
    ob.rotation_euler = axis.to_track_quat("Z", "Y").to_euler()
    return ob


class Craft:
    """A small hover transport."""

    def __init__(self, i, mats, p0, velocity, t0, size=1.0):
        self.p0, self.v, self.t0 = Vector(p0), Vector(velocity), t0
        b = Builder(f"craft{i}", "fx")
        prof = [(0.02, -4.4), (0.55, -4.0), (1.05, -3.0), (1.25, -1.0), (1.2, 1.2), (0.9, 2.6), (0.35, 3.6), (0.05, 3.9)]
        b.revolve(mats["craft"], (0, 0, 0), (1, 0, 0), prof, 24)
        b.box(mats["dark"], (-3.0, 0, 0.45), (1.5, 1.9, 0.55), 0.2)
        for s in (-1, 1):
            b.box(mats["craft"], (0.8, s * 1.7, -0.1), (1.1, 1.6, 0.18), 0.05)
            b.cyl(mats["craft"], (-0.3, s * 2.6, -0.2), (2.3, s * 2.6, -0.2), 0.55, 0.48, seg=16)
            b.cyl(mats["dark"], (2.3, s * 2.6, -0.2), (2.5, s * 2.6, -0.2), 0.36, seg=16)
        b.box(mats["craft"], (3.0, 0, 1.3), (1.2, 0.14, 1.7), 0.05)
        for x in (-1.6, -0.6, 0.4, 1.4):
            for s in (-1, 1):
                b.box(mats["dark"], (x, s * 1.22, 0.25), (0.55, 0.12, 0.42), 0.04)
        b.cyl(mats["beacon"], (0.2, 0, -1.25), (0.2, 0, -1.45), 0.18, seg=8)
        self.root = bpy.data.objects.new(f"craft{i}_root", None)
        link(self.root, "fx")
        self.root.scale = (size, size, size)
        for ob in b.build():
            ob.data.shade_smooth() if ob.name.endswith("craft") else None
            ob.parent = self.root

    def animate(self, t):
        p = self.p0 + self.v * (t - self.t0)
        p.z += 0.5 * math.sin(t * 1.3 + self.p0.x)
        self.root.location = p


class Flock:
    def __init__(self, mats, centre, radius, count, seed, speed):
        rng = random.Random(seed)
        self.centre, self.radius, self.speed = Vector(centre), radius, speed
        self.birds = []
        wing = bpy.data.meshes.new("wing")
        wing.from_pydata([(0.22, 0, 0), (-0.18, 0, 0), (-0.22, 0.55, 0), (0.0, 1.05, 0)], [], [[0, 1, 2, 3]])
        wing.materials.append(mats["dark"])
        for i in range(count):
            root = bpy.data.objects.new("bird", None)
            link(root, "fx")
            wings = []
            for s in (-1, 1):
                w = bpy.data.objects.new("wing", wing)
                w.parent, w.scale = root, (1, s, 1)
                link(w, "fx")
                wings.append((w, s))
            offset = Vector((rng.gauss(0, radius * 0.22), rng.gauss(0, radius * 0.22), rng.gauss(0, radius * 0.07)))
            self.birds.append((root, wings, offset, rng.uniform(0, 6)))

    def animate(self, t):
        heading = math.pi + 0.12 * math.sin(t * 0.21)
        travel = Vector((-self.speed * (t % 40 - 20), 6 * math.sin(t * 0.3), 3 * math.sin(t * 0.17)))
        for root, wings, off, ph in self.birds:
            root.location = self.centre + off + travel
            root.rotation_euler.z = heading
            flap = 0.55 * math.sin(t * 9.0 + ph)
            for w, s in wings:
                w.rotation_euler.x = flap * s


def build(mats):
    drifts = []
    plume("steam_left", P(172, 1712, 450), P(22, 1538, 450), 13, 0.085, 3.0, drifts)
    plume("steam_mid", P(548, 1735, 500), P(432, 1606, 500), 12, 0.070, 11.0, drifts)
    plume("steam_right", P(1575, 1905, 420), P(1405, 1610, 420), 23, 0.060, 23.0, drifts)
    plume("steam_city", P(1250, 1800, 760), P(1180, 1640, 760), 16, 0.040, 31.0, drifts)
    plume("smoke_hut", P(286, 1812, 172), P(255, 1700, 172), 2.6, 0.22, 41.0, drifts)

    craft = [Craft(0, mats, P(240, 1636, 600), (-6.5, 0, 0), 2.0),
             Craft(1, mats, P(362, 1666, 640), (-6.0, 0, 0), 2.0, 0.85),
             Craft(2, mats, P(806, 1632, 600), (-7.0, 0, 0.0), 2.0),
             Craft(3, mats, (-42, 720, 80), (-8.0, 0, 0.3), 30.0, 1.35),
             Craft(4, mats, (95, 560, 62), (-9.0, 0, 0.1), 34.0, 1.0),
             Craft(5, mats, (-30, 620, 150), (7.0, 0, 0.0), 38.0, 1.0)]
    flocks = [Flock(mats, P(520, 1000, 380), 26, 17, 5, 2.6),
              Flock(mats, (20, 560, 300), 30, 13, 9, 3.2)]

    def animate(t):
        for i, d in enumerate(drifts):
            d.outputs[0].default_value = t * (0.20 if i < 4 else 0.45)
        for c in craft:
            c.animate(t)
        for f in flocks:
            f.animate(t)

    return animate
