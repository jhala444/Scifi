"""Mesh, curve and object helpers. Geometry is accumulated into few large meshes."""
import math
import bpy
from mathutils import Vector, Matrix


def collection(name):
    c = bpy.data.collections.get(name)
    if not c:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def link(obj, coll):
    collection(coll).objects.link(obj)
    return obj


class Builder:
    """Collects verts and faces, one bucket per material, then makes one object each."""

    def __init__(self, name, coll):
        self.name, self.coll, self.buckets = name, coll, {}

    def _b(self, mat):
        return self.buckets.setdefault(mat.name, (mat, [], []))

    def faces(self, mat, verts, faces):
        _, V, F = self._b(mat)
        n = len(V)
        V.extend(verts)
        F.extend([[n + i for i in f] for f in faces])

    def box(self, mat, center, size, bevel=0.0, rot=None):
        """Box with chamfered edges so that every edge catches light."""
        c = Vector(center)
        hx, hy, hz = (s * 0.5 for s in size)
        b = min(bevel, hx * 0.45, hy * 0.45, hz * 0.45)
        R = rot if rot is not None else Matrix.Identity(3)
        h = (hx, hy, hz)
        verts, idx = [], {}
        # three verts per corner: one on each of the faces meeting there
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    s = (sx, sy, sz)
                    for axis in range(3):
                        p = [s[k] * (h[k] if k == axis else h[k] - b) for k in range(3)]
                        idx[(s, axis)] = len(verts)
                        verts.append(c + R @ Vector(p))
        F = []
        for axis in range(3):                       # six main faces
            a1, a2 = [k for k in range(3) if k != axis]
            for sa in (-1, 1):
                quad = []
                for s1, s2 in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    s = [0, 0, 0]
                    s[axis], s[a1], s[a2] = sa, s1, s2
                    quad.append(idx[(tuple(s), axis)])
                F.append(quad)
        if b > 0:
            for axis in range(3):                   # twelve edge chamfers
                a1, a2 = [k for k in range(3) if k != axis]
                for s1 in (-1, 1):
                    for s2 in (-1, 1):
                        lo, hi = [0, 0, 0], [0, 0, 0]
                        lo[axis], hi[axis] = -1, 1
                        lo[a1] = hi[a1] = s1
                        lo[a2] = hi[a2] = s2
                        lo, hi = tuple(lo), tuple(hi)
                        F.append([idx[(lo, a1)], idx[(hi, a1)], idx[(hi, a2)], idx[(lo, a2)]])
            for sx in (-1, 1):                      # eight corners
                for sy in (-1, 1):
                    for sz in (-1, 1):
                        s = (sx, sy, sz)
                        F.append([idx[(s, 0)], idx[(s, 1)], idx[(s, 2)]])
        # make winding point outward
        out = []
        for f in F:
            pts = [verts[i] for i in f]
            n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
            mid = sum(pts, Vector()) / len(pts)
            out.append(f if n.dot(mid - c) >= 0 else f[::-1])
        self.faces(mat, verts, out)

    def cyl(self, mat, p0, p1, r0, r1=None, seg=12, caps=True):
        p0, p1 = Vector(p0), Vector(p1)
        r1 = r0 if r1 is None else r1
        d = (p1 - p0).normalized()
        a = d.orthogonal().normalized()
        b = d.cross(a)
        V = []
        for p, r in ((p0, r0), (p1, r1)):
            for i in range(seg):
                t = 2 * math.pi * i / seg
                V.append(p + (a * math.cos(t) + b * math.sin(t)) * r)
        F = [[i, (i + 1) % seg, seg + (i + 1) % seg, seg + i] for i in range(seg)]
        if caps:
            F.append(list(range(seg - 1, -1, -1)))
            F.append(list(range(seg, 2 * seg)))
        self.faces(mat, V, F)

    def revolve(self, mat, origin, axis, profile, seg=40):
        """profile: [(radius, height along axis), ...]"""
        o, d = Vector(origin), Vector(axis).normalized()
        a = d.orthogonal().normalized()
        b = d.cross(a)
        V = []
        for r, h in profile:
            for i in range(seg):
                t = 2 * math.pi * i / seg
                V.append(o + d * h + (a * math.cos(t) + b * math.sin(t)) * r)
        F = []
        for j in range(len(profile) - 1):
            k = j * seg
            F += [[k + i, k + (i + 1) % seg, k + seg + (i + 1) % seg, k + seg + i] for i in range(seg)]
        self.faces(mat, V, F)

    def build(self, smooth=()):
        objs = []
        for key, (mat, V, F) in self.buckets.items():
            me = bpy.data.meshes.new(f"{self.name}_{key}")
            me.from_pydata([tuple(v) for v in V], [], F)
            me.materials.append(mat)
            me.update()
            ob = bpy.data.objects.new(me.name, me)
            link(ob, self.coll)
            objs.append(ob)
        self.buckets = {}
        return objs


def mesh_object(name, V, F, mat, coll, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in V], [], F)
    if mat:
        me.materials.append(mat)
    if smooth:
        me.shade_smooth()
    me.update()
    return link(bpy.data.objects.new(name, me), coll)


def tube(name, points, radius, mat, coll, res=3):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = res
    cu.use_fill_caps = True
    sp = cu.splines.new("POLY")
    sp.points.add(len(points) - 1)
    for i, p in enumerate(points):
        sp.points[i].co = (*p, 1)
    cu.materials.append(mat)
    return link(bpy.data.objects.new(name, cu), coll)


def sag(p0, p1, drop, out=Vector((0, 0, 0)), n=18):
    """Hanging cable between two points."""
    p0, p1 = Vector(p0), Vector(p1)
    return [p0.lerp(p1, t) + Vector((0, 0, -drop)) * (4 * t * (1 - t)) + out * math.sin(math.pi * t)
            for t in (i / n for i in range(n + 1))]


def instancer(name, points, rots, scales, child, coll, sway=0.0, sway_speed=1.6):
    """Geometry-nodes instancing of `child` on points, with optional wind sway."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in points], [], [])
    for attr, data in (("rot", rots), ("scl", scales)):
        a = me.attributes.new(attr, "FLOAT_VECTOR", "POINT")
        a.data.foreach_set("vector", [c for v in data for c in v])
    ob = link(bpy.data.objects.new(name, me), coll)

    ng = bpy.data.node_groups.new(name + "_gn", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    inst = N.new("GeometryNodeInstanceOnPoints")
    info = N.new("GeometryNodeObjectInfo")
    info.inputs["Object"].default_value = child

    def named(attr):
        n = N.new("GeometryNodeInputNamedAttribute")
        n.data_type = "FLOAT_VECTOR"
        n.inputs["Name"].default_value = attr
        return n.outputs[0]

    rot = named("rot")
    if sway:
        t = N.new("GeometryNodeInputSceneTime")
        pos = N.new("GeometryNodeInputPosition")
        sep = N.new("ShaderNodeSeparateXYZ")
        L.new(pos.outputs[0], sep.inputs[0])

        def math_node(op, a, b=None):
            n = N.new("ShaderNodeMath")
            n.operation = op
            for i, v in enumerate((a, b)):
                if v is None:
                    continue
                if isinstance(v, (int, float)):
                    n.inputs[i].default_value = v
                else:
                    L.new(v, n.inputs[i])
            return n.outputs[0]

        phase = math_node("ADD", math_node("MULTIPLY", t.outputs["Seconds"], sway_speed),
                          math_node("MULTIPLY", sep.outputs["X"], 0.11))
        phase = math_node("ADD", phase, math_node("MULTIPLY", sep.outputs["Y"], 0.07))
        wob = math_node("MULTIPLY", math_node("SINE", phase), sway)
        comb = N.new("ShaderNodeCombineXYZ")
        L.new(wob, comb.inputs["Y"])
        add = N.new("ShaderNodeVectorMath")
        add.operation = "ADD"
        L.new(rot, add.inputs[0])
        L.new(comb.outputs[0], add.inputs[1])
        rot = add.outputs[0]

    e2r = N.new("FunctionNodeEulerToRotation")
    L.new(rot, e2r.inputs[0])
    L.new(gi.outputs[0], inst.inputs["Points"])
    L.new(info.outputs["Geometry"], inst.inputs["Instance"])
    L.new(e2r.outputs[0], inst.inputs["Rotation"])
    L.new(named("scl"), inst.inputs["Scale"])
    L.new(inst.outputs[0], go.inputs[0])
    ob.modifiers.new("gn", "NODES").node_group = ng
    return ob


def hide_source(obj):
    """Instance sources live far under the ground and are excluded from rays."""
    obj.location = (0, 0, -5000)
    obj.hide_render = True
    obj.hide_viewport = True
    return obj
