# -*- coding: utf-8 -*-
"""Idle animation from the FULL-BODY front figure of the turnaround.

## Why this is the right source

`_turnaround.png`'s first figure is a complete head-to-boots illustration at
815 px tall, painted with soft gradients. It is the full-body 2D HD art that was
asked for; the portrait is only chest-up, so it cannot be used for a full-body
sprite.

Measured smoothness (adjacent-pixel colour delta, lower = smoother):

    _turnaround.png        p90 = 10,  hard jumps 3.3%
    shenqingya.png         p90 = 38,  hard jumps 6.9%

So the turnaround is actually the *smoother* of the two. Earlier versions looked
blocky only because they were forced through 128x160 + a 40-colour palette.

## This script

    crop figure  -> key chroma -> feather edge -> scale with LANCZOS
    -> 2 frames (upper body 4 px lower on frame 2) -> save at full resolution

Frame 384x512 (figure ~480 px tall). No palette reduction, no block snapping.

Usage:
    python make_idle_fullbody.py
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
    """Soften the cut edge so it does not read as a die-cut sticker."""
    a = np.asarray(im).copy()
    alpha = a[:, :, 3]
    for _ in range(rounds):
        op = alpha > 128
        edge = np.zeros_like(op)
        edge[1:, :] |= ~op[:-1, :]
        edge[:-1, :] |= ~op[1:, :]
        edge[:, 1:] |= ~op[:, :-1]
        edge[:, :-1] |= ~op[:, 1:]
        sel = edge & op
        alpha[sel] = 170
    a[:, :, 3] = alpha
    return Image.fromarray(a, "RGBA")


def figures(im, expect=4, min_gap=30):
    """Column-projection split; returns bboxes left to right."""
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


def upper_shift(f, dy, hip_ratio=0.60, overlap=6):
    """Move only the body above the hip; the boots stay byte-identical."""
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
    ap.add_argument("--out", default=os.path.join(
        APP, "godot/assets/char/idle_front_hd.png"))
    ap.add_argument("--dy", type=int, default=4)
    ap.add_argument("--fill", type=float, default=0.94)
    a = ap.parse_args()

    im = Image.open(a.src).convert("RGBA")
    im = feather(key_magenta(im), 2)
    boxes = figures(im)
    print("figures:", boxes)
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
    print("scaled -> %dx%d  (LANCZOS, k=%.3f)" % (w, h, k))

    cell = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    cell.alpha_composite(fig, ((FW - w) // 2, FH - h))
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
    print("  motion rows y%d..%d" % (ys.min(), ys.max()) if len(ys) else "  NO MOTION")

    #   confirm the boots did not move
    hip = int(FH * 0.60) + 6
    same = np.array_equal(np.asarray(f0)[hip:, :], np.asarray(f1)[hip:, :])
    print("  lower body identical: %s" % same)
    m0 = np.asarray(f0)[:, :, 3] > 8
    print("  colours %d (unquantised)" % len(np.unique(np.asarray(f0)[m0][:, :3], axis=0)))


if __name__ == "__main__":
    main()
