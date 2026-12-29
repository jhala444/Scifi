#!/usr/bin/env python3
"""Render frames of the film.

    python render.py --frames 0::20 --quality final --out frames     # job 0 of 20
    python render.py --frames mids --quality final --out stills      # one still per shot
    python render.py --frames 49,145 --quality look --out look
Frames already on disk are skipped, so an interrupted run simply resumes.
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402

from film.config import TOTAL, SHOT_FRAMES, N_SHOTS  # noqa: E402
from film.build import build  # noqa: E402


def parse_frames(spec):
    if spec == "all":
        return list(range(1, TOTAL + 1))
    if spec == "mids":
        return [i * SHOT_FRAMES + SHOT_FRAMES // 2 for i in range(N_SHOTS)]
    if "::" in spec:                       # job::jobs[::step]  (interleaved, so jobs finish together)
        parts = [int(p) for p in spec.split("::")]
        job, jobs = parts[0], parts[1]
        step = parts[2] if len(parts) > 2 else 1
        return list(range(1, TOTAL + 1, step))[job::jobs]
    out = []
    for piece in spec.split(","):
        if "-" in piece:
            a, b = piece.split("-")
            out += range(int(a), int(b) + 1)
        else:
            out.append(int(piece))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", default="all")
    ap.add_argument("--quality", default="final", choices=["test", "look", "preview", "final"])
    ap.add_argument("--out", default="frames")
    ap.add_argument("--max-minutes", type=float, default=0, help="stop cleanly before a CI time limit")
    ap.add_argument("--border", default="", help="x0,x1,y0,y1 fractions: render a crop (timing tests)")
    ap.add_argument("--samples", type=int, default=0)
    args = ap.parse_args()

    start = time.time()
    frames = parse_frames(args.frames)
    os.makedirs(args.out, exist_ok=True)
    todo = [f for f in frames if not os.path.exists(os.path.join(args.out, f"frame_{f:05d}.png"))]
    print(f"{len(frames)} frames requested, {len(todo)} to render at quality '{args.quality}'", flush=True)
    if not todo:
        return 0
    update = build(args.quality)
    scene = bpy.context.scene
    if args.samples:
        scene.cycles.samples = args.samples
        scene.cycles.adaptive_min_samples = min(scene.cycles.adaptive_min_samples, args.samples)
    if args.border:
        r = scene.render
        r.use_border = r.use_crop_to_border = True
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = map(float, args.border.split(","))
    done, longest = 0, 0.0
    for f in todo:
        if args.max_minutes and done and (time.time() - start + longest * 1.15) > args.max_minutes * 60:
            print(f"time budget reached after {done} frames; re-run the job to resume", flush=True)
            break
        t = time.time()
        shot = update(f)
        final = os.path.join(args.out, f"frame_{f:05d}.png")
        tmp = os.path.join(args.out, f".partial_{f:05d}.png")
        scene.render.filepath = os.path.abspath(tmp)
        bpy.ops.render.render(write_still=True)
        os.replace(tmp, final)
        took = time.time() - t
        longest = max(longest, took)
        done += 1
        print(f"FRAME {f:4d} shot {shot + 1:02d}  {took:7.1f}s  ({done}/{len(todo)})", flush=True)
        with open(os.path.join(args.out, f"times_{frames[0]:05d}.json"), "a") as fh:
            fh.write(json.dumps({"frame": f, "shot": shot + 1, "seconds": round(took, 2)}) + "\n")
    missing = [f for f in frames if not os.path.exists(os.path.join(args.out, f"frame_{f:05d}.png"))]
    return 3 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
