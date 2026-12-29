"""Assembles the whole scene and returns a per-frame update function."""
import time
import bpy
from mathutils import Vector

from . import city, fx, landscape, materials, shots, sky, towers, vegetation, village
from .config import FPS, TOTAL, QUALITY, F, SUN_DIR

BASE_EXPOSURE = 0.0


def render_settings(quality):
    scene = bpy.context.scene
    w, h, samples, threshold = QUALITY[quality]
    scene.render.engine = "CYCLES"
    scene.render.resolution_x, scene.render.resolution_y = w, h
    scene.render.fps = FPS
    scene.frame_start, scene.frame_end = 1, TOTAL
    c = scene.cycles
    c.device = "CPU"
    c.samples, c.use_adaptive_sampling = samples, True
    c.adaptive_threshold, c.adaptive_min_samples = threshold, min(24, samples)
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    c.denoising_prefilter = "ACCURATE"
    c.denoising_quality = "HIGH"
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 8, 3, 3
    c.transmission_bounces, c.volume_bounces, c.transparent_max_bounces = 4, 1, 16
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect = 8.0
    c.use_light_tree = True
    c.volume_biased = True
    c.volume_step_rate, c.volume_max_steps = 1.0, 96
    c.use_animated_seed = False
    scene.render.use_persistent_data = True     # keep the BVH between frames
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    im = scene.render.image_settings
    im.file_format, im.color_mode, im.color_depth, im.compression = "PNG", "RGB", "8", 60


def build(quality, verbose=True):
    t0 = time.time()

    def log(msg):
        if verbose:
            print(f"[build {time.time() - t0:6.1f}s] {msg}", flush=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    render_settings(quality)
    mats = materials.library()
    sky_drift = sky.world()
    sun = sky.sun()
    cloud_drift = sky.cloud_shadow()
    log("sky")
    land = landscape.Land()
    exclude = village.build(land, mats)
    exclude += [((u - 826) * y / F, y, 1.6) for u, v, y in village.FARMERS]
    log("village")
    hoist = towers.tower_07(mats)
    towers.tower_06(mats)
    log("towers")
    landscape.terrain(land, mats)
    landscape.crops(land, mats, exclude)
    landscape.grass(land, mats)
    landscape.fence(land, mats)
    log("land")
    forest = vegetation.Forest(mats)
    vegetation.plant(forest, land)
    workers = village.farmers(land, mats)
    log("trees and farmers")
    city.city(mats)
    city.valley(mats, forest.clusters[0])
    city.mountains(mats)
    log("city and mountains")
    animate_air = fx.build(mats)
    camera = shots.make_camera()
    log("effects and camera")

    def update(frame):
        scene = bpy.context.scene
        scene.frame_set(frame)
        t = (frame - 1) / FPS
        shot = shots.apply(camera, frame, BASE_EXPOSURE)
        direction = Vector(shots.SHOTS[shot].get("sun", SUN_DIR)).normalized()
        sun.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()
        animate_air(t)
        hoist.location.z = -0.35 * t + 5.0
        forest.animate(t)
        for w in workers:
            w.animate(t)
        sky_drift.outputs[0].default_value = t * 0.0016
        cloud_drift.outputs[0].default_value = t * 2.2
        return shot

    return update
