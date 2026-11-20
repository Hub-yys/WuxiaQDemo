# -*- coding: utf-8 -*-
"""Idle animation cut straight from the ORIGINAL portrait - HD, no cel shading.

## Why this source

`assets/portrait/shenqingya.png` is the painted 2D HD artwork (400x500, soft
brush strokes, gradient hair, no outline). Everything derived from the generated
turnaround feels like pixel art because **that generation used "flat cel shading
+ 1px black outline"**, which is a cartoon style by construction.

So the idle is built from the portrait itself:

    1. key out the portrait's flat backdrop
    2. crop the figure (head to waist - the portrait is chest-up)
    3. extend the robe downward so the frame is full-body
    4. two frames: upper body 3 px lower on the second

No palette reduction, no nearest-neighbour, no block snapping.

Output: `idle_front_hd.png`, 2 frames of 320x400.

Usage:
    python make_idle_from_portrait.py
"""
import argparse
import os

import numpy as np
from PIL import Image

APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FW, FH = 320, 400


def key_backdrop(im):
    """The portrait sits on a light neutral backdrop - sample the corners."""
    a = np.asarray(im.convert("RGB")).astype(np.int16)
    h, w = a.shape[0], a.shape[1]
    corners = np.array([a[3, 3], a[3, w - 4], a[h - 4, 3], a[h - 4, w - 4]])
    bgc = np.median(corners, axis=0).astype(np.int16)
    d = np.abs(a - bgc[None, None, :]).sum(axis=2)
    bg = d < 40
    alpha = np.where(bg, 0, 255).astype(np.uint8)
    #   1px feather so the cut edge is not a hard die-cut line
    for _ in range(2):
        op = alpha > 128
        edge = np.zeros_like(op)
        edge[1:, :] |= ~op[:-1, :]
        edge[:-1, :] |= ~op[1:, :]
        edge[:, 1:] |= ~op[:, :-1]
        edge[:, :-1] |= ~op[:, 1:]
        alpha[edge & op] = 180
    return Image.fromarray(np.dstack([a.astype(np.uint8), alpha]), "RGBA")


def trim(im, thr=40):
    a = np.asarray(im)
    m = a[:, :, 3] > thr
    rows = np.where(m.any(axis=1))[0]
    cols = np.where(m.any(axis=0))[0]
    return im.crop((cols[0], rows[0], cols[-1] + 1, rows[-1] + 1))


def extend_robe(fig, target_h):
    """The portrait stops at the waist; continue the robe so the frame is full body."""
    a = np.asarray(fig).copy()
    h, w = a.shape[0], a.shape[1]
    need = target_h - h
    if need <= 0:
        return fig

    #   sample the last 8 rows to get the robe's own colours
    tail = a[h - 8:h]
    extra = np.zeros((need, w, 4), np.uint8)
    for i in range(need):
        src = tail[i % 8]
        u = i / float(max(1, need - 1))
        #   narrow slightly toward the hem and darken a touch
        shrink = int(round(w * 0.10 * u))
        row = src.copy()
        row[:shrink] = 0
        row[w - shrink:] = 0
        rgb = row[:, :3].astype(np.float32) * (1.0 - 0.22 * u)
        extra[i, :, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
        extra[i, :, 3] = row[:, 3]
    return Image.fromarray(np.vstack([a, extra]), "RGBA")


def upper_shift(f, dy, hip_ratio=0.62, overlap=4):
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
    ap.add_argument("--src", default=os.path.join(
        APP, "godot/assets/portrait/shenqingya.png"))
    ap.add_argument("--out", default=os.path.join(
        APP, "godot/assets/char/idle_front_hd.png"))
    ap.add_argument("--dy", type=int, default=4)
    ap.add_argument("--fill", type=float, default=0.94)
    a = ap.parse_args()

    im = Image.open(a.src).convert("RGBA")
    print("portrait", im.size)
    im = key_backdrop(im)
    fig = trim(im)
    print("figure", fig.size)

    #   scale to the frame: width fits, height fills
    k = (FH * a.fill) / float(fig.height)
    w = max(1, int(round(fig.width * k)))
    h = max(1, int(round(fig.height * k)))
    if w > FW * 0.96:
        k *= (FW * 0.96) / w
        w = max(1, int(round(fig.width * k)))
        h = max(1, int(round(fig.height * k)))
    fig = fig.resize((w, h), Image.LANCZOS)
    print("scaled", fig.size)

    fig = extend_robe(fig, FH)
    cell = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    cell.alpha_composite(fig, ((FW - fig.width) // 2, FH - fig.height))

    f0 = cell
    f1 = upper_shift(cell, a.dy)

    out = Image.new("RGBA", (FW * 2, FH), (0, 0, 0, 0))
    out.alpha_composite(f0, (0, 0))
    out.alpha_composite(f1, (FW, 0))
    out.save(a.out)
    print("saved", a.out, out.size)

    for n, f in (("f0", f0), ("f1", f1)):
        m = np.asarray(f)[:, :, 3] > 8
        r = np.where(m.any(axis=1))[0]
        print("  %s head=%d foot=%d" % (n, r[0], r[-1]))
    d = np.abs(np.asarray(f0).astype(np.int16) - np.asarray(f1).astype(np.int16)).sum(axis=2)
    ys = np.where((d > 10).any(axis=1))[0]
    print("  differ rows span y%d..%d" % (ys.min(), ys.max()) if len(ys) else "  no diff")
    m0 = np.asarray(f0)[:, :, 3] > 8
    print("  colours %d (no quantisation)" % len(np.unique(np.asarray(f0)[m0][:, :3], axis=0)))


if __name__ == "__main__":
    main()
