"""World sky with painted-looking cloud layers, the sun and a drifting cloud shadow."""
import bpy
from mathutils import Vector

from .config import SUN_DIR, SUN_COLOR, SUN_STRENGTH
from .materials import NT, sky_group
from .lib import mesh_object


def world():
    w = bpy.data.worlds.new("sky")
    bpy.context.scene.world = w
    w.use_nodes = True
    w.node_tree.nodes.clear()
    t = NT(w.node_tree)
    d = t.n("ShaderNodeTexCoord").outputs["Generated"]
    sky = t.n("ShaderNodeGroup", node_tree=sky_group())
    t.put(sky.inputs[0], d)
    col = sky.outputs[0]
    drift = t.n("ShaderNodeValue")
    drift.name = drift.label = "drift"
    moved = t.vmath("ADD", d, t.combine(drift.outputs[0], 0.0, 0.0))
    e = t.xyz(t.vmath("NORMALIZE", d))[2]
    above = t.step(0.03, 0.14, e)
    # broad soft grey-blue bands, then brighter wisps
    band = t.step(0.50, 0.68, t.noise(moved, 1.6, 5, 0.52, stretch=(1.0, 1.0, 5.5)))
    col = t.mix(t.math("MULTIPLY", band, above), col, t.vmath("MULTIPLY", col, (0.75, 0.80, 0.86)))
    wisp = t.step(0.56, 0.78, t.noise(t.vmath("ADD", moved, (4.1, 2.0, 0.3)), 2.6, 9, 0.68, stretch=(1.0, 1.0, 6.5)))
    col = t.mix(t.math("MULTIPLY", t.math("MULTIPLY", wisp, above), 0.7), col, (0.72, 0.74, 0.75))
    bg = t.n("ShaderNodeBackground")
    t.put(bg.inputs["Color"], col)
    bg.inputs["Strength"].default_value = 1.0
    out = t.n("ShaderNodeOutputWorld")
    t.put(out.inputs["Surface"], bg.outputs[0])
    w.cycles.sampling_method = "MANUAL"
    w.cycles.sample_map_resolution = 1024
    return drift


def sun():
    data = bpy.data.lights.new("sun", "SUN")
    data.energy, data.color = SUN_STRENGTH, SUN_COLOR
    data.angle = 0.0093                    # the real sun: 0.53 degrees
    ob = bpy.data.objects.new("sun", data)
    bpy.context.scene.collection.objects.link(ob)
    ob.rotation_euler = SUN_DIR.to_track_quat("Z", "Y").to_euler()
    return ob


def cloud_shadow():
    """A cloud that only casts shadow: foreground falls into shade, the crest stays lit."""
    h = 320.0
    shift = SUN_DIR * ((h + 14.0) / SUN_DIR.z)
    corners = [Vector((x, y, -14.0)) + shift for x, y in ((-900, -500), (900, -500), (900, 700), (-900, 700))]
    m = bpy.data.materials.new("cloud_shadow")
    m.use_nodes = True
    m.node_tree.nodes.clear()
    t = NT(m.node_tree)
    p = t.n("ShaderNodeNewGeometry").outputs["Position"]
    z = t.xyz(p)[2]
    ground = t.vmath("SUBTRACT", p, t.vmath("SCALE", tuple(SUN_DIR),
                     scale=t.math("DIVIDE", t.math("ADD", z, 14.0), SUN_DIR.z)))
    drift = t.n("ShaderNodeValue")
    drift.name = "drift"
    moved = t.vmath("ADD", ground, t.combine(drift.outputs[0], 0.0, 0.0))
    x, y, _ = t.xyz(ground)
    wob = t.math("MULTIPLY", t.math("SUBTRACT", t.noise(moved, 0.022, 5, 0.6), 0.5), 110.0)
    edge = t.math("ADD", t.math("ADD", y, wob), t.math("MULTIPLY", x, -0.25))
    near = t.math("SUBTRACT", 1.0, t.step(72.0, 112.0, edge))
    patches = t.math("MULTIPLY", t.step(0.56, 0.70, t.noise(moved, 0.007, 4)), t.step(250.0, 330.0, y))
    # a gap in the cloud keeps the farmhouse and its farmer in the sun, as painted
    gap = t.vmath("LENGTH", t.combine(t.math("MULTIPLY", t.math("SUBTRACT", x, 12.0), 0.8),
                                      t.math("SUBTRACT", y, 62.0), 0.0))
    near = t.math("MULTIPLY", near, t.step(8.0, 16.0, t.math("ADD", gap, t.math("MULTIPLY", wob, 0.12))))
    mask = t.math("MAXIMUM", near, patches)
    keep = t.math("SUBTRACT", 1.0, t.math("MULTIPLY", mask, 0.72))
    tr = t.n("ShaderNodeBsdfTransparent")
    t.put(tr.inputs["Color"], t.combine(keep, keep, keep))
    out = t.n("ShaderNodeOutputMaterial")
    t.put(out.inputs["Surface"], tr.outputs[0])
    ob = mesh_object("cloud_shadow", corners, [[0, 1, 2, 3]], m, "sky")
    for ray in ("camera", "diffuse", "glossy", "transmission", "volume_scatter"):
        setattr(ob, "visible_" + ray, False)
    return drift
