"""Procedural PBR materials, the sky function and analytic aerial perspective.

The haze is solved exactly in every material (exponential height fog), so it is
noise free and costs almost nothing. Haze colour is the sky function itself, so
distant objects melt into exactly the sky behind them.
"""
import bpy
from .config import SUN_DIR, VALLEY_Z

SKY_STOPS = [  # elevation (sin) -> linear colour, calibrated through AgX to the painting
    (-0.20, (0.34, 0.37, 0.37)), (-0.02, (0.52, 0.62, 0.66)), (0.06, (0.50, 0.61, 0.68)),
    (0.18, (0.40, 0.51, 0.61)), (0.33, (0.31, 0.42, 0.53)), (0.53, (0.19, 0.27, 0.38)),
    (1.00, (0.08, 0.15, 0.30)),
]
FOG = dict(d0=0.00150, H=190.0, d1=0.00085, H1=24.0, start=110.0, cap=2.0)


class NT:
    """Tiny helper for writing node trees."""

    def __init__(self, tree):
        self.t = tree

    def n(self, kind, **props):
        node = self.t.nodes.new(kind)
        for k, v in props.items():
            setattr(node, k, v)
        return node

    def put(self, sock, val):
        if isinstance(val, bpy.types.NodeSocket):
            self.t.links.new(val, sock)
        else:
            sock.default_value = val

    def math(self, op, a, b=None, c=None, clamp=False):
        node = self.n("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self.put(node.inputs[i], v)
        return node.outputs[0]

    def vmath(self, op, a, b=None, scale=None):
        node = self.n("ShaderNodeVectorMath", operation=op)
        self.put(node.inputs[0], a)
        if b is not None:
            self.put(node.inputs[1], b)
        if scale is not None:
            self.put(node.inputs["Scale"], scale)
        return node.outputs["Value"] if op in ("DOT_PRODUCT", "LENGTH") else node.outputs[0]

    def mix(self, fac, a, b, blend="MIX"):
        node = self.n("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        self.put(node.inputs[0], fac)
        self.put(node.inputs[6], (*a, 1) if isinstance(a, tuple) else a)
        self.put(node.inputs[7], (*b, 1) if isinstance(b, tuple) else b)
        return node.outputs[2]

    def ramp(self, fac, stops):
        node = self.n("ShaderNodeValToRGB")
        cr = node.color_ramp
        while len(cr.elements) < len(stops):
            cr.elements.new(0.5)
        for el, (pos, col) in zip(cr.elements, stops):
            el.position, el.color = pos, (*col, 1)
        self.put(node.inputs[0], fac)
        return node.outputs[0]

    def step(self, edge0, edge1, x):
        node = self.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        self.put(node.inputs[0], x)
        self.put(node.inputs[1], edge0)
        self.put(node.inputs[2], edge1)
        return node.outputs[0]

    def noise(self, vec, scale, detail=4.0, rough=0.55, stretch=None):
        if stretch:
            vec = self.vmath("MULTIPLY", vec, stretch)
        node = self.n("ShaderNodeTexNoise")
        self.put(node.inputs["Vector"], vec)
        node.inputs["Scale"].default_value = scale
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = rough
        return node.outputs[0]

    def xyz(self, vec):
        node = self.n("ShaderNodeSeparateXYZ")
        self.put(node.inputs[0], vec)
        return node.outputs

    def combine(self, x, y, z):
        node = self.n("ShaderNodeCombineXYZ")
        for i, v in enumerate((x, y, z)):
            self.put(node.inputs[i], v)
        return node.outputs[0]


_groups = {}


def sky_group():
    if "sky" in _groups:
        return _groups["sky"]
    g = bpy.data.node_groups.new("SkyColor", "ShaderNodeTree")
    g.interface.new_socket(name="Vector", in_out="INPUT", socket_type="NodeSocketVector")
    g.interface.new_socket(name="Color", in_out="OUTPUT", socket_type="NodeSocketColor")
    t = NT(g)
    gi, go = t.n("NodeGroupInput"), t.n("NodeGroupOutput")
    d = t.vmath("NORMALIZE", gi.outputs[0])
    e = t.xyz(d)[2]
    fac = t.math("DIVIDE", t.math("ADD", e, 0.2), 1.2, clamp=True)
    base = t.ramp(fac, [((p + 0.2) / 1.2, c) for p, c in SKY_STOPS])
    toward = t.math("MAXIMUM", t.vmath("DOT_PRODUCT", d, tuple(SUN_DIR)), 0.0)
    glow = t.math("MULTIPLY", t.math("POWER", toward, 5.0), 0.75)
    out = t.mix(glow, base, (0.95, 0.80, 0.60))
    g.links.new(out, go.inputs[0])
    _groups["sky"] = g
    return g


def fog_group():
    if "fog" in _groups:
        return _groups["fog"]
    g = bpy.data.node_groups.new("AerialFog", "ShaderNodeTree")
    g.interface.new_socket(name="Shader", in_out="INPUT", socket_type="NodeSocketShader")
    g.interface.new_socket(name="Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
    t = NT(g)
    gi, go = t.n("NodeGroupInput"), t.n("NodeGroupOutput")
    geo, lp = t.n("ShaderNodeNewGeometry"), t.n("ShaderNodeLightPath")
    pz = t.xyz(geo.outputs["Position"])[2]
    inc = geo.outputs["Incoming"]
    iz = t.xyz(inc)[2]
    dist = lp.outputs["Ray Length"]
    dz = t.math("MULTIPLY", t.math("MULTIPLY", iz, dist), -1.0)
    cz = t.math("SUBTRACT", pz, dz)
    run = t.math("MAXIMUM", t.math("SUBTRACT", dist, FOG["start"]), 0.0)
    tau = 0.0
    for d0, h in ((FOG["d0"], FOG["H"]), (FOG["d1"], FOG["H1"])):
        k = t.math("DIVIDE", dz, h)
        small = t.math("LESS_THAN", t.math("ABSOLUTE", k), 0.01)
        k = t.math("ADD", k, t.math("MULTIPLY", small, 0.025))
        k = t.math("MAXIMUM", k, -40.0)
        integ = t.math("DIVIDE", t.math("SUBTRACT", 1.0, t.math("EXPONENT", t.math("MULTIPLY", k, -1.0))), k)
        at_cam = t.math("EXPONENT", t.math("DIVIDE", t.math("SUBTRACT", VALLEY_Z, cz), h))
        part = t.math("MULTIPLY", t.math("MULTIPLY", run, d0), t.math("MULTIPLY", at_cam, integ))
        tau = t.math("ADD", tau, part)
    # soft ceiling so far ridges keep a readable silhouette
    tau = t.math("MULTIPLY", t.math("SUBTRACT", 1.0, t.math("EXPONENT", t.math("DIVIDE", tau, -FOG["cap"]))), FOG["cap"])
    fac = t.math("SUBTRACT", 1.0, t.math("EXPONENT", t.math("MULTIPLY", tau, -1.0)))
    fac = t.math("MULTIPLY", fac, lp.outputs["Is Camera Ray"], clamp=True)
    view = t.vmath("SCALE", inc, scale=-1.0)
    v = t.xyz(view)
    flat = t.combine(v[0], v[1], t.math("MAXIMUM", v[2], 0.0))
    sky = t.n("ShaderNodeGroup", node_tree=sky_group())
    t.put(sky.inputs[0], flat)
    em = t.n("ShaderNodeEmission")
    t.put(em.inputs["Color"], sky.outputs[0])
    mix = t.n("ShaderNodeMixShader")
    t.put(mix.inputs[0], fac)
    g.links.new(gi.outputs[0], mix.inputs[1])
    g.links.new(em.outputs[0], mix.inputs[2])
    g.links.new(mix.outputs[0], go.inputs[0])
    _groups["fog"] = g
    return g


def material(name, build):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    t = NT(m.node_tree)
    shader = build(t)
    fog = t.n("ShaderNodeGroup", node_tree=fog_group())
    t.put(fog.inputs[0], shader)
    out = t.n("ShaderNodeOutputMaterial")
    t.put(out.inputs["Surface"], fog.outputs[0])
    # Haze is light scattered towards the lens, never a lamp. Without this Cycles
    # would sample every triangle in the valley as a mesh light.
    m.cycles.emission_sampling = "NONE"
    return m


def principled(t, color, rough=0.6, metal=0.0, normal=None, emit=None, emit_strength=0.0):
    b = t.n("ShaderNodeBsdfPrincipled")
    t.put(b.inputs["Base Color"], (*color, 1) if isinstance(color, tuple) else color)
    t.put(b.inputs["Roughness"], rough)
    t.put(b.inputs["Metallic"], metal)
    if normal is not None:
        t.put(b.inputs["Normal"], normal)
    if emit is not None:
        t.put(b.inputs["Emission Color"], (*emit, 1) if isinstance(emit, tuple) else emit)
        t.put(b.inputs["Emission Strength"], emit_strength)
    return b.outputs[0]


def bump(t, height, strength, distance, normal=None):
    b = t.n("ShaderNodeBump")
    t.put(b.inputs["Strength"], strength)
    t.put(b.inputs["Distance"], distance)
    t.put(b.inputs["Height"], height)
    if normal is not None:
        t.put(b.inputs["Normal"], normal)
    return b.outputs[0]


def pos(t):
    return t.n("ShaderNodeNewGeometry").outputs["Position"]


def paint(name, color, rough=0.48, grime=True):
    """Weathered coil-coated steel: tone patches, rain streaks, dirt in the corners."""
    def build(t):
        p = pos(t)
        patch = t.step(0.38, 0.62, t.noise(p, 0.045, 3))
        col = t.mix(patch, color, tuple(c * 0.90 for c in color))
        streak = t.step(0.50, 0.80, t.noise(p, 1.0, 5, 0.65, stretch=(0.30, 0.30, 0.012)))
        col = t.mix(t.math("MULTIPLY", streak, 0.52), col, (0.20, 0.17, 0.13))
        speck = t.step(0.62, 0.78, t.noise(p, 0.9, 6, 0.7))
        col = t.mix(t.math("MULTIPLY", speck, 0.18), col, (0.16, 0.14, 0.12))
        if grime:
            ao = t.n("ShaderNodeAmbientOcclusion", samples=2, only_local=True)
            ao.inputs["Distance"].default_value = 2.5
            corner = t.math("SUBTRACT", 1.0, ao.outputs["AO"])
            col = t.mix(t.math("MULTIPLY", corner, 0.75), col, (0.11, 0.095, 0.075))
        r = t.math("ADD", rough - 0.1, t.math("MULTIPLY", t.noise(p, 0.18, 4), 0.2))
        n = bump(t, t.noise(p, 0.55, 3), 0.25, 0.12)
        n = bump(t, t.noise(p, 6.0, 2), 0.2, 0.02, n)
        return principled(t, col, r, 0.0, n)
    return material(name, build)


def rough_surface(name, c1, c2, scale=1.0, rough=0.75, metal=0.0, stretch=None,
                  bump_s=0.4, bump_d=0.03, translucent=0.0, per_object=0.0):
    def build(t):
        p = pos(t)
        n1 = t.noise(p, scale, 5, 0.6, stretch=stretch)
        col = t.mix(t.step(0.36, 0.66, n1), c1, c2)
        col = t.mix(t.math("MULTIPLY", t.step(0.4, 0.7, t.noise(p, scale * 7, 3)), 0.3),
                    col, tuple(c * 0.55 for c in c1))
        if per_object:
            oi = t.n("ShaderNodeObjectInfo")
            k = t.math("ADD", 1.0 - per_object, t.math("MULTIPLY", oi.outputs["Random"], 2 * per_object))
            col = t.vmath("SCALE", col, scale=k)
        nrm = bump(t, t.noise(p, scale * 4, 4, stretch=stretch), bump_s, bump_d) if bump_s else None
        sh = principled(t, col, rough, metal, nrm)
        if translucent:
            tr = t.n("ShaderNodeBsdfTranslucent")
            t.put(tr.inputs["Color"], t.vmath("MULTIPLY", col, (1.6, 1.9, 0.8)))
            mix = t.n("ShaderNodeMixShader")
            mix.inputs[0].default_value = translucent
            t.put(mix.inputs[1], sh)
            t.put(mix.inputs[2], tr.outputs[0])
            sh = mix.outputs[0]
        return sh
    return material(name, build)


def glow(name, color, strength):
    return material(name, lambda t: principled(t, (0.02, 0.02, 0.02), 0.4, 0.0, None, color, strength))


def facade(name, wall, lit_share=0.06):
    """City wall with a real window grid, glossy glass and a few lit rooms."""
    def build(t):
        g = t.n("ShaderNodeNewGeometry")
        x, y, z = t.xyz(g.outputs["Position"])
        nz = t.xyz(g.outputs["True Normal"])[2]
        u = t.math("DIVIDE", t.math("ADD", x, y), 3.4)
        w = t.math("DIVIDE", z, 3.7)
        fu, fw = t.math("FRACT", u), t.math("FRACT", w)
        win = t.math("MULTIPLY",
                     t.math("MULTIPLY", t.math("GREATER_THAN", fu, 0.24), t.math("LESS_THAN", fu, 0.82)),
                     t.math("MULTIPLY", t.math("GREATER_THAN", fw, 0.34), t.math("LESS_THAN", fw, 0.82)))
        win = t.math("MULTIPLY", win, t.math("LESS_THAN", t.math("ABSOLUTE", nz), 0.5))
        cell = t.combine(t.math("FLOOR", u), t.math("FLOOR", w), 0.0)
        wn = t.n("ShaderNodeTexWhiteNoise")
        t.put(wn.inputs["Vector"], cell)
        rnd = wn.outputs["Value"]
        dirt = t.step(0.4, 0.75, t.noise(g.outputs["Position"], 0.08, 4, stretch=(1, 1, 0.15)))
        col = t.mix(t.math("MULTIPLY", dirt, 0.45), wall, (0.16, 0.14, 0.12))
        glass = t.mix(rnd, (0.035, 0.055, 0.075), (0.11, 0.14, 0.17))
        col = t.mix(win, col, glass)
        rough = t.math("SUBTRACT", 0.8, t.math("MULTIPLY", win, 0.72))
        lit = t.math("MULTIPLY", win, t.math("GREATER_THAN", rnd, 1.0 - lit_share))
        return principled(t, col, rough, 0.0, None, (1.0, 0.82, 0.55), t.math("MULTIPLY", lit, 1.4))
    return material(name, build)


ROW_SPACING = 1.9


def row_coord(t, x, y):
    """Same contour curve that the crop instances follow (see landscape.row_y)."""
    bend = t.math("MULTIPLY", t.math("SINE", t.math("DIVIDE", x, 37.0)), 4.0)
    return t.math("ADD", t.math("ADD", y, t.math("MULTIPLY", x, 0.10)), bend)


def ground(name):
    def build(t):
        p = pos(t)
        x, y, z = t.xyz(p)
        vor = t.n("ShaderNodeTexVoronoi", feature="F1")
        t.put(vor.inputs["Vector"], t.vmath("MULTIPLY", p, (0.6, 1.0, 0.0)))
        vor.inputs["Scale"].default_value = 0.028
        plot = t.xyz(vor.outputs["Color"])[0]
        col = t.ramp(plot, [(0.0, (0.200, 0.195, 0.070)), (0.35, (0.320, 0.255, 0.095)),
                            (0.65, (0.235, 0.225, 0.075)), (1.0, (0.400, 0.310, 0.125))])
        row = t.math("SINE", t.math("MULTIPLY", row_coord(t, x, y), 6.2832 / ROW_SPACING))
        fade = t.math("SUBTRACT", 1.0, t.step(180.0, 420.0, y))
        furrow = t.math("MULTIPLY", t.step(-0.1, 0.9, row), t.math("MULTIPLY", fade, 0.6))
        col = t.mix(furrow, col, (0.120, 0.095, 0.050))
        mott = t.step(0.35, 0.7, t.noise(p, 0.11, 5, 0.65))
        col = t.mix(t.math("MULTIPLY", mott, 0.4), col, (0.135, 0.135, 0.050))
        a = t.n("ShaderNodeAttribute", attribute_name="path")
        edge = t.math("ADD", a.outputs["Fac"], t.math("MULTIPLY", t.math("SUBTRACT", t.noise(p, 0.6, 4), 0.5), 0.8))
        dirt = t.mix(t.noise(p, 0.9, 5), (0.30, 0.20, 0.11), (0.17, 0.115, 0.065))
        col = t.mix(t.step(0.35, 0.65, edge), col, dirt)
        n = bump(t, t.noise(p, 0.45, 6, 0.65), 0.6, 0.6)
        n = bump(t, t.noise(p, 3.5, 4), 0.5, 0.08, n)
        return principled(t, col, 0.9, 0.0, n)
    return material(name, build)


def library():
    """Every material in the film, by short name."""
    _groups.clear()
    m = {}
    m["paint"] = paint("paint", (0.80, 0.755, 0.675))
    m["paint2"] = paint("paint2", (0.69, 0.66, 0.595))
    m["recess"] = paint("recess", (0.22, 0.23, 0.235), 0.55)
    m["decal"] = paint("decal", (0.115, 0.11, 0.095), 0.5, False)
    m["steel"] = rough_surface("steel", (0.20, 0.205, 0.21), (0.30, 0.30, 0.29), 0.5, 0.45, 0.6, bump_s=0.2)
    m["cable"] = rough_surface("cable", (0.085, 0.09, 0.095), (0.14, 0.14, 0.14), 0.8, 0.55, 0.0, bump_s=0.0)
    m["beacon"] = glow("beacon", (1.0, 0.06, 0.02), 14.0)
    m["wall_a"] = facade("wall_a", (0.46, 0.45, 0.42))
    m["wall_b"] = facade("wall_b", (0.30, 0.31, 0.32))
    m["wall_c"] = facade("wall_c", (0.55, 0.52, 0.47))
    m["roof_red"] = rough_surface("roof_red", (0.30, 0.12, 0.055), (0.20, 0.13, 0.09), 0.3, 0.7)
    m["ground"] = ground("ground")
    m["valley"] = rough_surface("valley", (0.075, 0.095, 0.042), (0.17, 0.15, 0.085), 0.012, 0.95, bump_s=0.6, bump_d=4.0)
    m["mountain"] = rough_surface("mountain", (0.055, 0.075, 0.060), (0.16, 0.15, 0.12), 0.004, 0.95, bump_s=1.0, bump_d=45.0)
    m["crop"] = rough_surface("crop", (0.28, 0.30, 0.095), (0.58, 0.45, 0.16), 0.035, 0.65, bump_s=0.0, translucent=0.38)
    m["grass"] = rough_surface("grass", (0.14, 0.17, 0.055), (0.31, 0.28, 0.10), 0.09, 0.7, bump_s=0.0, translucent=0.35)
    m["leaf"] = rough_surface("leaf", (0.042, 0.078, 0.018), (0.125, 0.160, 0.040), 0.35, 0.55, bump_s=0.0, translucent=0.32, per_object=0.3)
    m["bark"] = rough_surface("bark", (0.075, 0.055, 0.035), (0.16, 0.12, 0.08), 1.5, 0.9, stretch=(1, 1, 0.12), bump_s=0.8, bump_d=0.08)
    m["plank"] = rough_surface("plank", (0.125, 0.082, 0.045), (0.27, 0.19, 0.11), 2.2, 0.82, stretch=(1, 1, 0.06), bump_s=0.7)
    m["plank2"] = rough_surface("plank2", (0.070, 0.048, 0.030), (0.17, 0.125, 0.080), 2.2, 0.85, stretch=(1, 1, 0.06), bump_s=0.7)
    m["thatch"] = rough_surface("thatch", (0.26, 0.175, 0.085), (0.58, 0.43, 0.22), 9.0, 0.95, stretch=(1.0, 0.09, 0.09), bump_s=1.0, bump_d=0.05)
    m["tin"] = rough_surface("tin", (0.16, 0.115, 0.075), (0.30, 0.25, 0.18), 1.1, 0.55, 0.35, stretch=(1.0, 0.1, 0.1), bump_s=0.3)
    m["dark"] = rough_surface("dark", (0.012, 0.010, 0.008), (0.025, 0.02, 0.015), 1.0, 0.95, bump_s=0.0)
    m["shirt"] = rough_surface("shirt", (0.62, 0.63, 0.65), (0.50, 0.52, 0.56), 6.0, 0.85, bump_s=0.4, bump_d=0.01)
    m["trouser"] = rough_surface("trouser", (0.025, 0.030, 0.045), (0.055, 0.06, 0.075), 6.0, 0.85, bump_s=0.3, bump_d=0.01)
    m["straw"] = rough_surface("straw", (0.42, 0.29, 0.13), (0.58, 0.43, 0.22), 14.0, 0.8, bump_s=0.8, bump_d=0.008)
    m["skin"] = rough_surface("skin", (0.33, 0.18, 0.11), (0.40, 0.23, 0.15), 8.0, 0.55, bump_s=0.0)
    m["craft"] = paint("craft", (0.60, 0.61, 0.62), 0.35, False)
    return m
