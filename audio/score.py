#!/usr/bin/env python3
"""The soundscape, synthesised in code: wind, far city, birds, fields, craft."""
import argparse
import wave

import numpy as np

SR, DUR = 48000, 40.0
N = int(SR * DUR)
T = np.arange(N) / SR
rng = np.random.default_rng(12)


def band(x, lo, hi):
    """Soft band-pass in the frequency domain."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    gain = 1 / (1 + (lo / np.maximum(f, 1e-3)) ** 4) / (1 + (f / hi) ** 4)
    return np.fft.irfft(X * gain, len(x))


def norm(x):
    return x / (np.sqrt(np.mean(x ** 2)) + 1e-9)


def per_shot(levels, ramp=0.3):
    """One level per 4 s shot, cross-faded at the cuts."""
    env = np.repeat(np.array(levels, float), SR * 4)[:N]
    k = int(SR * ramp)
    c = np.cumsum(np.r_[np.full(k // 2, env[0]), env, np.full(k - k // 2, env[-1])])
    return (c[k:] - c[:-k]) / k


def gusts(speed):
    pts = rng.uniform(0.35, 1.0, int(DUR * speed) + 3)
    return np.interp(T * speed, np.arange(len(pts)), pts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="sound.wav")
    out = ap.parse_args().out
    mix = np.zeros((2, N))
    #             01    02    03    04    05    06    07    08    09    10
    wind_low = [0.7, 0.6, 0.35, 0.8, 0.7, 0.8, 1.0, 0.7, 0.5, 0.8]
    wind_high = [0.2, 0.2, 0.05, 0.6, 0.5, 0.7, 0.9, 0.35, 0.15, 0.3]
    city = [0.35, 0.25, 0.1, 0.3, 0.35, 0.2, 0.1, 0.55, 1.0, 0.45]
    birds = [0.7, 1.0, 0.8, 0.0, 0.0, 0.0, 0.1, 0.1, 0.2, 0.8]
    field = [0.5, 0.9, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.5]

    for ch in range(2):
        noise = rng.standard_normal(N)
        mix[ch] += 0.060 * norm(band(noise, 60, 420)) * gusts(0.45) * per_shot(wind_low)
        mix[ch] += 0.022 * norm(band(rng.standard_normal(N), 700, 2600)) * gusts(0.9) ** 2 * per_shot(wind_high)
        mix[ch] += 0.020 * norm(band(rng.standard_normal(N), 2800, 9000)) * gusts(1.6) ** 3 * per_shot(field)
        hum = sum(np.sin(2 * np.pi * f * T + rng.uniform(0, 6)) * a for f, a in
                  ((55, 1.0), (82.6, 0.6), (110.3, 0.35), (164.2, 0.15)))
        traffic = norm(band(rng.standard_normal(N), 90, 700)) * gusts(0.3)
        mix[ch] += (0.010 * hum + 0.022 * traffic) * per_shot(city)

    for _ in range(130):                                   # birdsong
        t0 = rng.uniform(0, DUR - 0.5)
        level = birds[int(t0 // 4)]
        if rng.random() > level:
            continue
        pan, base = rng.uniform(0.1, 0.9), rng.uniform(2600, 5200)
        for k in range(int(rng.integers(2, 6))):
            ln = rng.uniform(0.035, 0.11)
            i = int((t0 + k * rng.uniform(0.09, 0.15)) * SR)
            t = np.arange(int(ln * SR)) / SR
            f = base * (1 + rng.uniform(-0.25, 0.35) * t / ln) + 220 * np.sin(2 * np.pi * 38 * t)
            s = 0.022 * level * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / ln) ** 2
            j = min(N, i + len(s))
            if i < N:
                mix[0, i:j] += s[: j - i] * (1 - pan)
                mix[1, i:j] += s[: j - i] * pan

    for t0, peak, level in ((2.0, 3.0, 0.015), (30.0, 2.2, 0.085), (35.0, 2.5, 0.03)):     # craft passes
        d = T - (t0 + 0.0)
        env = np.exp(-((d / (peak * 0.55)) ** 2))
        pitch = 1.07 - 0.14 / (1 + np.exp(-d * 2.5))
        engine = sum(np.sin(2 * np.pi * np.cumsum(f * pitch) / SR) * a for f, a in ((118, 1), (236, 0.45), (474, 0.2)))
        rush = norm(band(rng.standard_normal(N), 180, 1600))
        s = level * (0.35 * engine + 0.8 * rush) * env
        pan = np.clip(0.5 - d * 0.2, 0.1, 0.9)             # passes right to left
        mix[0] += s * (1 - pan)
        mix[1] += s * pan

    winch = 0.006 * (np.sin(2 * np.pi * 96 * T) + 0.4 * np.sin(2 * np.pi * 291 * T)) * per_shot([0, 0, 0, 1, 0, 0, 0, 0, 0, 0])
    mix += winch

    fade = np.minimum(1, np.minimum(T / 1.0, (DUR - T) / 1.4))
    mix *= fade
    mix *= 0.7 / max(1e-9, np.abs(mix).max())
    data = (mix.T * 32767).astype("<i2").tobytes()
    with wave.open(out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data)
    print("wrote", out)


if __name__ == "__main__":
    main()
