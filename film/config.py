"""Shared numbers: the reference-camera mapping, sun, timing and quality presets."""
import math
from mathutils import Vector

FPS = 24
SHOT_FRAMES = 96          # 4 s per shot
N_SHOTS = 10
TOTAL = SHOT_FRAMES * N_SHOTS

# Reference camera. The painting was measured in a 1652 x 2254 pixel space.
F, CX, HZ = 2600.0, 826.0, 1620.0   # focal length (px), centre column, horizon row


def P(u, v, y):
    """World point that lands on reference pixel (u, v) at depth y."""
    return Vector(((u - CX) * y / F, y, (HZ - v) * y / F))


def M(px, y):
    """Metres covered by px reference pixels at depth y."""
    return px * y / F


VALLEY_Z = -62.0

# Low warm morning sun from the right, slightly on the camera side.
SUN_DIR = Vector((0.69, -0.57, 0.45)).normalized()
SUN_COLOR = (1.0, 0.865, 0.69)
SUN_STRENGTH = 6.8

# width, height, max samples, adaptive noise threshold
QUALITY = {
    "test":    (270, 480, 24, 0.05),
    "look":    (540, 960, 48, 0.03),
    "preview": (540, 960, 64, 0.025),
    "final":   (1080, 1920, 128, 0.018),
}
