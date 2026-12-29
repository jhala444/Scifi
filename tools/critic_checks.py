#!/usr/bin/env python3
"""The measured half of the critic: objective faults, no opinions.

Fails on missing, black or blank frames. Reports clipping, crushed shadows,
frozen or flickering frames, colour drift from the painting and render times.
"""
import argparse
import glob
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

SHOT, SHOTS = 96, 10


def expected(mode):
    if mode == "stills":
        return [i * SHOT + 48 for i in range(SHOTS)]
    return list(range(1, SHOT * SHOTS + 1, 2 if mode == "preview" else 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", default="frames")
    ap.add_argument("--mode", default="final", choices=["stills", "preview", "final"])
    ap.add_argument("--out", default="out")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    want = expected(args.mode)
    path = lambda f: os.path.join(args.frames, f"frame_{f:05d}.png")

    missing, broken, warn, per_shot = [], [], [], {}
    prev = None
    for f in want:
        if not os.path.exists(path(f)):
            missing.append(f)
            continue
        try:
            img = np.asarray(Image.open(path(f)).convert("RGB").resize((270, 480), Image.BOX), np.float32)
        except OSError:
            broken.append(f)
            continue
        luma = img @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        shot = (f - 1) // SHOT
        if luma.mean() < 12 or luma.std() < 4:
            broken.append(f)
        clipped = float((img.min(axis=2) >= 253).mean())
        crushed = float((img.max(axis=2) <= 3).mean())
        per_shot.setdefault(shot, []).append((float(luma.mean()), clipped, crushed))
        if clipped > 0.02:
            warn.append(f"frame {f}: {clipped:.1%} clipped highlights")
        if crushed > 0.03:
            warn.append(f"frame {f}: {crushed:.1%} crushed shadows")
        if prev and prev[1] == shot and args.mode != "stills":
            if np.abs(img - prev[2]).mean() < 0.05:
                warn.append(f"frame {f}: frozen (same as {prev[0]})")
            if abs(float(luma.mean()) - prev[3]) > 6:
                warn.append(f"frame {f}: brightness jumps {prev[3]:.0f} -> {luma.mean():.0f}")
        prev = (f, shot, img, float(luma.mean()))

    lines = [f"# Critic checks ({args.mode})", "",
             f"Frames: {len(want) - len(missing)}/{len(want)}, missing {len(missing)}, broken {len(broken)}", "",
             "| shot | mean brightness | clipped | crushed |", "|---|---|---|---|"]
    for shot, v in sorted(per_shot.items()):
        a = np.array(v)
        lines.append(f"| {shot + 1} | {a[:, 0].mean():.0f} | {a[:, 1].max():.2%} | {a[:, 2].max():.2%} |")

    hero = next((f for f in (1, 48) if os.path.exists(path(f))), None)
    if hero:
        targets = json.load(open(os.path.join(os.path.dirname(__file__), "targets.json")))["points"]
        im = Image.open(path(hero)).convert("RGB")
        lines += ["", f"## Colour against the painting (frame {hero})", "",
                  "| area | painting | render | worst channel gap |", "|---|---|---|---|"]
        for name, ((fx, fy), ref) in targets.items():
            x, y, r = int(fx * im.width), int(fy * im.height), max(2, im.width // 180)
            got = im.crop((x - r, y - r, x + r, y + r)).resize((1, 1), Image.BOX).getpixel((0, 0))
            gap = max(abs(a - b) for a, b in zip(got, ref))
            lines.append(f"| {name} | {tuple(ref)} | {got} | {gap} |")
            if gap > 45:
                warn.append(f"colour drift on {name}: {gap}")

    times = []
    for tf in glob.glob(os.path.join(args.frames, "times_*.json")):
        times += [json.loads(line) for line in open(tf)]
    if times:
        sec = np.array([t["seconds"] for t in times])
        lines += ["", "## Render time", "", f"Average {sec.mean():.0f} s per frame, slowest {sec.max():.0f} s."]
        if args.mode == "stills":
            hours = sec.mean() * SHOT * SHOTS / 20 / 3600
            lines.append(f"Projected final render on 20 parallel jobs: about {hours:.1f} hours.")

    lines += ["", "## Warnings", ""] + ([f"- {w}" for w in warn[:60]] or ["- none"])
    report = "\n".join(lines) + "\n"
    print(report)
    open(os.path.join(args.out, "report.md"), "w").write(report)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(report)

    picks = [f for f in (i * SHOT + 48 for i in range(SHOTS)) for f in [f if f in want else f - 1] if os.path.exists(path(f))]
    if picks:
        sheet = Image.new("RGB", (270 * 5, 480 * 2))
        for k, f in enumerate(picks[:10]):
            tile = Image.open(path(f)).convert("RGB").resize((270, 480), Image.LANCZOS)
            d = ImageDraw.Draw(tile)
            d.rectangle((0, 0, 44, 16), fill=(0, 0, 0))
            d.text((5, 3), f"{(f - 1) // SHOT + 1:02d}", fill=(255, 255, 255))
            sheet.paste(tile, ((k % 5) * 270, (k // 5) * 480))
        sheet.save(os.path.join(args.out, "contact_sheet.jpg"), quality=92)
    return 1 if missing or broken else 0


if __name__ == "__main__":
    sys.exit(main())
