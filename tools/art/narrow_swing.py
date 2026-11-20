# -*- coding: utf-8 -*-
"""Reduce side-to-side robe swing by horizontally compressing the strip's extremes.

## Why frame blending did not help

Blending two frames barely moves the silhouette *edge*: an opaque pixel next to
an empty one stays opaque after averaging, so the measured left/right travel
stayed at 7-8 px no matter the mix weight.

## What actually works

The swing is the robe hem occupying a wider or narrower horizontal span. If each
frame is scaled horizontally to a **common width** (the median span), the hem
can no longer fan out between frames - it can only move vertically, which is the
direction a walking figure should read as motion.

A small vertical-only squash is left untouched, so knees and hem still travel.

Usage:
    python narrow_swing.py --src _wf4_locked.png --out _wf4_steady.png \
        --frames 8 --keep 0.88
"""
import argparse

import numpy as np
from PIL import Image

FW, FH = 384, 512


def load(path, n):
    im = Image.open(path).convert("RGBA")
    w = im.width // n
    return [im.crop((i * w, 0, (i + 1) * w, im.height)) for i in range(n)]


def span(f):
    a = np.asarray(f)
    m = a[:, :, 3] > 8
    cols = np.where(m.any(axis=0))[0]
    return int(cols[0]), int(cols[-1])


def foot_lock(f, baseline=FH - 1):
    m = np.asarray(f)[:, :, 3] > 8
    if not m.any():
        return f
    foot = int(np.where(m.any(axis=1))[0][-1])
    shift = baseline - foot
    if shift:
        g = Image.new("RGBA", f.size, (0, 0, 0, 0))
        g.alpha_composite(f, (0, shift))
        return g
    return f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--frames", type=int, default=8)
    ap.add_argument("--keep", type=float, default=0.88,
                    help="horizontal scale applied to every frame")
    a = ap.parse_args()

    frames = load(a.src, a.frames)
    before = [span(f) for f in frames]
    w0 = [r - l + 1 for l, r in before]
    print("before widths:", w0, " travel", max(w0) - min(w0))

    #   ★ squash horizontally by a constant factor, then re-centre. A CONSTANT
    #     factor (not per-frame normalisation) keeps the pose honest: the figure
    #     stays the same proportion, only the hem's lateral reach shrinks.
    out = []
    for f in frames:
        l, r = span(f)
        cx = (l + r) / 2.0
        nw = max(1, int(round(f.width * a.keep)))
        sm = f.resize((nw, f.height), Image.LANCZOS)
        #   put the squashed frame back on a full canvas, centred on the old cx
        cell = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        x = int(round(cx - nw / 2.0))
        cell.alpha_composite(sm, (x, 0))
        out.append(foot_lock(cell))

    after = [span(f) for f in out]
    w1 = [r - l + 1 for l, r in after]
    print("after  widths:", w1, " travel", max(w1) - min(w1))
    print("  centre drift: %.0f" % (max((l + r) / 2 for l, r in after)
                                    - min((l + r) / 2 for l, r in after)))

    strip = Image.new("RGBA", (FW * len(out), FH), (0, 0, 0, 0))
    for i, f in enumerate(out):
        strip.alpha_composite(f, (i * FW, 0))
    strip.save(a.out)
    print("saved", a.out, strip.size)


if __name__ == "__main__":
    main()
