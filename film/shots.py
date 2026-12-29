"""The ten shots. Each is 4 s with one slow move and gentle ease at both ends."""
import math
import bpy
from mathutils import Vector

from .config import SHOT_FRAMES, N_SHOTS


def V(*a):
    return Vector(a)


# pos = camera start/end, aim = look-at start/end (None = level camera with lens shift)
SHOTS = [
    dict(name="01 establishing push-in", pos=(V(0, 0, 0), V(0.8, 10, 0.3)), aim=None,
         lens=(35.0, 35.9), shift=(0.184, 0.184), ev=0.0),
    dict(name="02 terraces to tower", pos=(V(-11, 86, -10.5), V(-10.5, 90, -7.0)), aim=(V(-6, 150, -27), V(34, 700, 240)),
         lens=(27.0, 27.0), ev=0.0),
    dict(name="03 farmhouse", pos=(V(5.6, 39.5, -9.0), V(8.0, 39.8, -9.1)), aim=(V(11.2, 62, -9.5), V(12.6, 62, -9.4)),
         lens=(46.0, 47.5), dof=(2.2, V(9.8, 60, -11.4)), ev=0.1),
    dict(name="04 number 07", pos=(V(-42, 430, 78), V(-39, 432, 128)), aim=(V(30, 700, 98), V(30, 700, 150)),
         lens=(70.0, 72.0), ev=-0.3, sun=(0.84, -0.33, 0.43)),
    dict(name="05 dish cluster", pos=(V(226, 402, 96), V(222, 406, 98)), aim=(V(120, 688, 113), V(122, 688, 114)),
         lens=(90.0, 106.0), ev=-0.45),
    dict(name="06 cable neck", pos=(V(157, 465, 250), V(103, 449, 258)), aim=(V(56, 712, 284), V(55, 712, 288)),
         lens=(100.0, 103.0), ev=-0.3, sun=(0.78, -0.47, 0.41)),
    dict(name="07 crown", pos=(V(-95, 335, 205), V(-84, 348, 220)), aim=(V(52, 712, 396), V(54, 712, 458)),
         lens=(66.0, 66.0), ev=-0.1),
    dict(name="08 tower 06", pos=(V(-20, 560, 40), V(-23, 568, 45)), aim=(V(-80, 1150, 112), V(-80, 1150, 138)),
         lens=(60.0, 67.0), ev=0.0),
    dict(name="09 city and steam", pos=(V(5, 330, 74), V(70, 330, 76)), aim=(V(140, 900, -52), V(200, 900, -52)),
         lens=(62.0, 62.0), ev=0.0),
    dict(name="10 pull back", pos=(V(3, 40, 1), V(-14, -120, 36)), aim=(V(20, 700, 112), V(-6, 700, 135)),
         lens=(33.0, 29.0), ev=0.0),
]
assert len(SHOTS) == N_SHOTS


def make_camera():
    cam = bpy.data.cameras.new("cam")
    cam.sensor_fit, cam.sensor_height = "VERTICAL", 36.0
    cam.clip_start, cam.clip_end = 0.5, 40000.0
    ob = bpy.data.objects.new("cam", cam)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.scene.camera = ob
    return ob


def locate(frame):
    """frame is 1-based; returns (shot index, 0..1 progress)."""
    i = min((frame - 1) // SHOT_FRAMES, N_SHOTS - 1)
    return i, ((frame - 1) - i * SHOT_FRAMES) / (SHOT_FRAMES - 1)


def apply(ob, frame, base_exposure):
    i, s = locate(frame)
    sh = SHOTS[i]
    e = 0.55 * s + 0.45 * s * s * (3 - 2 * s)

    def mix(pair):
        a, b = pair
        return a.lerp(b, e) if isinstance(a, Vector) else a + (b - a) * e

    cam = ob.data
    ob.location = mix(sh["pos"])
    cam.lens = mix(sh["lens"])
    if sh["aim"] is None:
        ob.rotation_euler = (math.pi / 2, 0, 0)
        cam.shift_y = mix(sh["shift"])
    else:
        ob.rotation_euler = (mix(sh["aim"]) - ob.location).to_track_quat("-Z", "Y").to_euler()
        cam.shift_y = 0.0
    dof = sh.get("dof")
    cam.dof.use_dof = bool(dof)
    if dof:
        cam.dof.aperture_fstop = dof[0]
        cam.dof.focus_distance = (dof[1] - ob.location).length
    bpy.context.scene.view_settings.exposure = base_exposure + sh["ev"]
    return i
