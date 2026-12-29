#!/usr/bin/env python3
"""Frames plus sound to MP4: a restrained lens vignette, fine grain, fades."""
import argparse
import subprocess


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", default="frames")
    ap.add_argument("--mode", default="final", choices=["preview", "final"])
    ap.add_argument("--audio", default="out/sound.wav")
    ap.add_argument("--out", default="out/megatower.mp4")
    a = ap.parse_args()
    rate = 12 if a.mode == "preview" else 24
    grain = "" if a.mode == "preview" else "noise=c0s=3:c0f=t+u,"
    vf = (f"vignette=angle=PI/9,eq=saturation=1.03,{grain}"
          "fade=t=in:st=0:d=0.6,fade=t=out:st=39.0:d=1.0,"
          "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p")
    subprocess.run([
        "ffmpeg", "-y", "-framerate", str(rate), "-pattern_type", "glob", "-i", f"{a.frames}/frame_*.png",
        "-i", a.audio, "-vf", vf, "-af", "loudnorm=I=-18:TP=-1.5:LRA=11,afade=t=out:st=38.8:d=1.2",
        "-r", "24", "-c:v", "libx264", "-preset", "slow", "-crf", "16",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-t", "40", "-movflags", "+faststart", a.out,
    ], check=True)


if __name__ == "__main__":
    main()
