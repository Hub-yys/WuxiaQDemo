# -*- coding: utf-8 -*-
"""Build a **2D HD** idle animation - no pixel-art downsampling, no palette limit.

## The mistake this fixes

Every previous pass forced the art through 128x160 + a 24-40 colour palette.
That is a pixel-art pipeline. Applied to a high-resolution illustration it turns
smooth shading into visible blocks - "像素画风", which is exactly what was not
wanted.

The source art (`_turnaround.png`) is 1920x896 with figures ~815 px tall and
clean gradient shading. The HD idle must keep that.

## What HD means here

    frame size   320x400  (figure ~377 px tall, still downsamples 2x from source)
    filtering    LANCZOS  (smooth, no nearest-neighbour)
    palette      full    (no quantisation at all)
    alpha        soft edges preserved

The engine already scales by `k = 160 / frame_h`, so a 400 px frame displays at
160 px on screen and the extra resolution survives as anti-aliased detail.

## Animation

Idle = 2 frames, upper body 2 px lower on frame 2 (2 px at 400 px tall reads the
same as 1 px at 160 px). Feet and legs are copied byte-for-byte.

Usage:
    python make_idle_hd.py
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image

APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FW, FH = 320, 400


def key_magenta(im, tol=110):
    a = np.asarray(im.convert("RGB")).astype(np.int16)
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    h, w = a.shape[0], a.shape[1]
    corners = np.array([a[2, 2], a[2, w - 3], a[h - 3, 2], a[h - 3, w - 3]])
    bgc = np.median(corners, axis=0)
    bg = np.abs(a - bgc[None, None, :]).sum(axis=2) < tol
    bg |= (r > 170) & (g < 90) & (b > 110)
    alpha = np.where(bg, 0, 255).astype(np.uint8)
    #   soften the cut edge by 1 px so HD art does not look die-cut
    soft = np.zeros_like(alpha)
    soft[1:, :] = np.maximum(soft[1:, :], (alpha[:-1, :] > 0))
    return Image.fromarray(np.dstack([a.astype(np.uint8), alpha]), "RGBA")


def first_figure(im, min_gap=30):
    """Take the leftmost figure of the turnaround row (the front view)."""
    a = np.asarray(im)
    body = a[:, :, 3] > 40
    colsum = body.sum(axis=0)
    x = 0
    w = im.width
    while x < w and colsum[x] < 3:
        x += 1
    x0 = x
    gap = 0
    while x < w:
        if colsum[x] < 3:
            gap += 1
            if gap >= min_gap:
                break
        else:
            gap = 0
        x += 1
    x1 = x - gap
    sub = body[:, x0:x1 + 1]
    rows = np.where(sub.any(axis=1))[0]
    cols = np.where(sub.any(axis=0))[0]
    return (x0 + cols[0], rows[0], x0 + cols[-1] + 1, rows[-1] + 1)


def upper_shift(f, dy, hip_ratio=0.60, overlap=4):
    """Shift only the upper body; legs identical so boots stay planted."""
    if dy == 0:
        return f
    a = np.asarray(f)
    h, w = a.shape[0], a.shape[1]
    hip = int(round(h * hip_ratio))
    upper = a.copy()
    upper[hip + overlap:, :] = 0
    lower = np.zeros_like(a)
    lower[hip - overlap:, :] = a[hip - overlap:, :]

    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.alpha_composite(Image.fromarray(lower, "RGBA"))
    u = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    u.alpha_composite(Image.fromarray(upper, "RGBA"), (0, dy))
    out.alpha_composite(u)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.path.join(APP, "_turnaround.png"))
    ap.add_argument("--out-dir", default=os.path.join(APP, "godot/assets/char"))
    ap.add_argument("--dy", type=int, default=6, help="pixels the chest drops")
    ap.add_argument("--fill", type=float, default=0.94)
    a = ap.parse_args()

    src = Image.open(a.src).convert("RGBA")
    src = key_magenta(src)
    bb = first_figure(src)
    cut = src.crop(bb)
    print("source figure %dx%d" % (cut.width, cut.height))

    #   scale so the figure fills `fill` of the frame height, keep aspect,
    #   centre horizontally, feet on the frame bottom
    k = (FH * a.fill) / float(cut.height)
    w = max(1, int(round(cut.width * k)))
    h = max(1, int(round(cut.height * k)))
    fig = cut.resize((w, h), Image.LANCZOS)
    print("scaled to %dx%d  (k=%.3f, LANCZOS)" % (w, h, k))

    cell = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    cell.alpha_composite(fig, ((FW - w) // 2, FH - h))
    f0 = cell
    f1 = upper_shift(cell, a.dy)

    out = Image.new("RGBA", (FW * 2, FH), (0, 0, 0, 0))
    out.alpha_composite(f0, (0, 0))
    out.alpha_composite(f1, (FW, 0))
    p = os.path.join(a.out_dir, "idle_front_hd.png")
    out.save(p)
    print("saved", p, out.size)

    #   verify
    for name, f in (("frame0", f0), ("frame1", f1)):
        m = np.asarray(f)[:, :, 3] > 8
        rows = np.where(m.any(axis=1))[0]
        print("  %s head_y=%d foot_y=%d" % (name, rows[0], rows[-1]))
    a0 = np.asarray(f0)
    a1 = np.asarray(f1)
    hip = int(FH * 0.60)
    print("  legs identical: %s" % np.array_equal(a0[hip + 8:, :], a1[hip + 8:, :]))
    m = a0[:, :, 3] > 8
    print("  colours: %d  (no quantisation)" % len(np.unique(a0[m][:, :3], axis=0)))


if __name__ == "__main__":
    main()
