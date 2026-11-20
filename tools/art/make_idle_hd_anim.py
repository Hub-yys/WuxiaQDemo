# -*- coding: utf-8 -*-
"""HD idle animation built from the painterly turnaround's FRONT figure.

## Idle needs parts moving at different amounts

Moving the whole sprite 1-2 px reads as jitter, not breathing. Real 2D idle has
layered motion:

    chest / shoulders   rises and falls the most     (+2..-2)
    head                follows the chest, slightly less (+1..-1)
    arms                sway outward a hair          (+1 horizontal)
    hem                 settles last                 (+1)

So the figure is cut into horizontal bands and each band is shifted by its own
amount. Cutting bands is safe here because the art is standing still with a
vertical silhouette; the seams land inside the robe where there is no contrast.

## Why bands instead of a skeleton

The HD art has no separable arm/leg layers (they overlap the robe), so rotating
them would tear. Vertical bands avoid that entirely - the body only moves
vertically in an idle anyway.

## Frames

4 frames, looping:  neutral -> inhale -> peak -> exhale.

Output: `idle_front_hd.png`, 4 columns of 384x512.

Usage:
    python make_idle_hd_anim.py
"""
import argparse
import os

import numpy as np
from PIL import Image

APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FW, FH = 384, 512


def key_magenta(im, tol=110):
    a = np.asarray(im.convert("RGB")).astype(np.int16)
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    h, w = a.shape[0], a.shape[1]
    corners = np.array([a[2, 2], a[2, w - 3], a[h - 3, 2], a[h - 3, w - 3]])
    bgc = np.median(corners, axis=0)
    bg = np.abs(a - bgc[None, None, :]).sum(axis=2) < tol
    bg |= (r > 170) & (g < 90) & (b > 110)
    alpha = np.where(bg, 0, 255).astype(np.uint8)
    return Image.fromarray(np.dstack([a.astype(np.uint8), alpha]), "RGBA")


def feather(im, rounds=2):
    a = np.asarray(im).copy()
    alpha = a[:, :, 3]
    for _ in range(rounds):
        op = alpha > 128
        edge = np.zeros_like(op)
        edge[1:, :] |= ~op[:-1, :]
        edge[:-1, :] |= ~op[1:, :]
        edge[:, 1:] |= ~op[:, :-1]
        edge[:, :-1] |= ~op[:, 1:]
        alpha[edge & op] = 170
    a[:, :, 3] = alpha
    return Image.fromarray(a, "RGBA")


def figures(im, expect=4, min_gap=30):
    a = np.asarray(im)
    body = a[:, :, 3] > 40
    colsum = body.sum(axis=0)
    runs = []
    x = 0
    w = im.width
    while x < w:
        if colsum[x] < 4:
            x += 1
            continue
        x0 = x
        gap = 0
        while x < w:
            if colsum[x] < 4:
                gap += 1
                if gap >= min_gap:
                    break
            else:
                gap = 0
            x += 1
        runs.append((x0, x - gap))
    runs.sort(key=lambda t: t[1] - t[0], reverse=True)
    runs = sorted(runs[:expect], key=lambda t: t[0])
    boxes = []
    for x0, x1 in runs:
        sub = body[:, x0:x1 + 1]
        rows = np.where(sub.any(axis=1))[0]
        cols = np.where(sub.any(axis=0))[0]
        boxes.append((x0 + cols[0], rows[0], x0 + cols[-1] + 1, rows[-1] + 1))
    return boxes


#   band edges as fractions of frame height: head | chest | waist | hem | legs
BANDS = [0.00, 0.22, 0.46, 0.66, 0.82, 1.00]

#   per-frame displacement for each band (head, chest, waist, hem, legs)
IDLE = [
    (0, 0, 0, 0, 0),        # neutral
    (1, 2, 1, 0, 0),        # inhale
    (2, 3, 2, 1, 0),        # peak
    (1, 1, 1, 0, 0),        # exhale
]


def apply_bands(cell, dys, overlap=4):
    """Shift each horizontal band by its own dy; legs stay put."""
    a = np.asarray(cell)
    h, w = a.shape[0], a.shape[1]
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    edges = [int(round(f * h)) for f in BANDS]
    for i, dy in enumerate(dys):
        y0, y1 = edges[i], edges[i + 1]
        if y1 <= y0:
            continue
        band = a[y0:y1, :].copy()
        #   extend the band slightly so neighbours do not gap when shifted
        a0 = max(0, y0 - overlap)
        a1 = min(h, y1 + overlap)
        patch = a[a0:a1, :]
        im = Image.fromarray(patch, "RGBA")
        out.alpha_composite(im, (0, a0 + dy))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.path.join(APP, "_turnaround_hd.png"))
    ap.add_argument("--out", default=os.path.join(
        APP, "godot/assets/char/idle_front_hd.png"))
    ap.add_argument("--fill", type=float, default=0.94)
    a = ap.parse_args()

    im = Image.open(a.src).convert("RGBA")
    im = feather(key_magenta(im), 2)
    boxes = figures(im)
    front = boxes[0]
    print("front figure %dx%d" % (front[2] - front[0], front[3] - front[1]))

    cut = im.crop(front)
    k = (FH * a.fill) / float(cut.height)
    w = max(1, int(round(cut.width * k)))
    h = max(1, int(round(cut.height * k)))
    if w > FW * 0.96:
        k *= (FW * 0.96) / w
        w = max(1, int(round(cut.width * k)))
        h = max(1, int(round(cut.height * k)))
    fig = cut.resize((w, h), Image.LANCZOS)
    print("scaled -> %dx%d (LANCZOS)" % (w, h))

    cell = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    cell.alpha_composite(fig, ((FW - w) // 2, FH - h))

    frames = [apply_bands(cell, dys) for dys in IDLE]
    out = Image.new("RGBA", (FW * len(frames), FH), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        out.alpha_composite(f, (i * FW, 0))
    out.save(a.out)
    print("saved", a.out, out.size, "= %d frames of %dx%d" % (len(frames), FW, FH))

    #   verify each region moves by a different amount, boots do not move
    base = np.asarray(frames[0]).astype(np.int16)
    for i, f in enumerate(frames):
        arr = np.asarray(f).astype(np.int16)
        d = np.abs(arr - base).sum(axis=2)
        parts = []
        for j, tag in enumerate(("head", "chest", "waist", "hem", "legs")):
            y0 = int(BANDS[j] * FH)
            y1 = int(BANDS[j + 1] * FH)
            parts.append("%s=%d" % (tag, int((d[y0:y1] > 10).sum())))
        print("  frame%d  %s" % (i, "  ".join(parts)))

    m = np.asarray(frames[0])[:, :, 3] > 8
    print("  colours %d (unquantised)" % len(np.unique(np.asarray(frames[0])[m][:, :3], axis=0)))


if __name__ == "__main__":
    main()
