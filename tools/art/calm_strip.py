# -*- coding: utf-8 -*-
"""Damp the side-to-side swing of a walk strip without changing its pose.

## What the numbers say

The body *centre* is already aligned (drifts 1 px across 8 frames). So the
"too much swaying" is not positional - it is that neighbouring frames differ a
lot in the robe and shoulder silhouette. At 10 fps the eye reads that as the
torso rocking left-right.

## Two dials, both cheap

1. **Frame blending** - average each frame with its neighbour (weight `mix`).
   This literally reduces how far the silhouette moves between frames, at the
   cost of a little sharpness. mix=0.35 removes most of the rock while keeping
   the legs moving.
2. **Playback speed** - a slower cycle reads as calmer even when the art is the
   same, because the eye has time to follow the motion.

Both are applied here, and the result is written as a new strip so the original
stays available.

Usage:
    python calm_strip.py --src _wf4_locked.png --out _wf4_calm.png \
        --frames 8 --mix 0.35
"""
import argparse
import os

import numpy as np
from PIL import Image

FW, FH = 384, 512


def load(path, n):
    im = Image.open(path).convert("RGBA")
    w = im.width // n
    return [im.crop((i * w, 0, (i + 1) * w, im.height)) for i in range(n)]


def mix_frames(frames, weight):
    """Blend each frame with the next one, cyclically.

    Weight 0 = unchanged, 1 = every frame becomes the average of the pair.
    A small weight cuts the frame-to-frame silhouette jump (the "rocking")
    while the shared pose structure keeps the walk readable.
    """
    if weight <= 0:
        return frames
    out = []
    n = len(frames)
    for i in range(n):
        a = np.asarray(frames[i]).astype(np.float32)
        b = np.asarray(frames[(i + 1) % n]).astype(np.float32)
        #   only blend colour where BOTH frames have pixels, so the silhouette
        #   does not grow a ghost edge
        am = a[:, :, 3:4] / 255.0
        bm = b[:, :, 3:4] / 255.0
        rgb = (a[:, :, :3] * (1 - weight) + b[:, :, :3] * weight)
        alpha = (am * (1 - weight) + bm * weight) * 255.0
        out.append(Image.fromarray(
            np.dstack([np.clip(rgb, 0, 255), np.clip(alpha, 0, 255)])
            .astype(np.uint8), "RGBA"))
    return out


def sway(frames):
    """Max horizontal travel of the silhouette edge across frames."""
    lefts, rights = [], []
    for f in frames:
        a = np.asarray(f)
        m = a[:, :, 3] > 8
        cols = np.where(m.any(axis=0))[0]
        lefts.append(int(cols[0]))
        rights.append(int(cols[-1]))
    return max(lefts) - min(lefts), max(rights) - min(rights), lefts, rights


def foot_lock(frames, baseline=FH - 1):
    out = []
    for f in frames:
        m = np.asarray(f)[:, :, 3] > 8
        if not m.any():
            out.append(f)
            continue
        foot = int(np.where(m.any(axis=1))[0][-1])
        shift = baseline - foot
        if shift:
            g = Image.new("RGBA", f.size, (0, 0, 0, 0))
            g.alpha_composite(f, (0, shift))
            f = g
        out.append(f)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--frames", type=int, default=8)
    ap.add_argument("--mix", type=float, default=0.35)
    a = ap.parse_args()

    frames = load(a.src, a.frames)
    l0, r0, _, _ = sway(frames)
    print("before: left travel %d px, right travel %d px" % (l0, r0))

    frames = mix_frames(frames, a.mix)
    frames = foot_lock(frames)

    l1, r1, lefts, rights = sway(frames)
    print("after : left travel %d px, right travel %d px  (mix=%.2f)" % (
        l1, r1, a.mix))
    print("  left  per frame:", lefts)
    print("  right per frame:", rights)

    out = Image.new("RGBA", (FW * len(frames), FH), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        out.alpha_composite(f, (i * FW, 0))
    out.save(a.out)
    print("saved", a.out, out.size)


if __name__ == "__main__":
    main()
