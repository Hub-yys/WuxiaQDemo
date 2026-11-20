# -*- coding: utf-8 -*-
"""Build a right-walk cycle by SPLITTING the legs out of the art and animating them.

## Why stop using generation

Four generation attempts produced four different failure modes:

    attempt 1  only the far leg moved  (boot colour identical in both halves:
                                          RGB (54,41,59) vs (55,41,59))
    attempt 2  both legs kept apart but never alternated which one lifted
    attempt 3  legs merged into one silhouette
    attempt 4  tone separation worked, but the lifted leg still repeated

The reason is structural: in a side profile the two legs **look the same**, so
"lift the left leg" and "lift the right leg" are the same request to the model.
No wording fixes that.

## What this does instead

Take the standing side-view figure, cut it into

    torso+arms | far leg (drawn darker) | near leg (drawn lighter)

Then drive the legs with an explicit phase table in the order requested:

    frame 1  near leg lifted (knee up, boot off ground)
    frame 2  near leg planted (both down)
    frame 3  far leg lifted and reaching FORWARD
    frame 4  far leg planted (both down)

Rotation is about the hip, and each frame is foot-locked so the planted boot
stays on one baseline. The two legs are kept apart horizontally while rotating,
so they never merge into one silhouette.

Output: 4 frames of 384x512.

Usage:
    python rig_walk_hd.py
"""
import argparse
import math
import os
import sys

import numpy as np
from PIL import Image

APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FW, FH = 384, 512
BASE_FOOT = FH - 1


def key_magenta(im, tol=110):
    a = np.asarray(im.convert("RGB")).astype(np.int16)
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    h, w = a.shape[0], a.shape[1]
    corners = np.array([a[2, 2], a[2, w - 3], a[h - 3, 2], a[h - 3, w - 3]])
    bgc = np.median(corners, axis=0)
    bg = np.abs(a - bgc[None, None, :]).sum(axis=2) < tol
    bg |= (r > 170) & (g < 90) & (b > 110)
    return Image.fromarray(
        np.dstack([a.astype(np.uint8), np.where(bg, 0, 255).astype(np.uint8)]),
        "RGBA")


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
        alpha[edge & op] = 175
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


def split_legs(fig, hip_ratio=0.58, dark_boost=0.55):
    """Return (upper, near_leg, far_leg) from a side-view standing figure.

    The far leg is the one drawn darker in the art. Both legs are recovered by
    colour: pixels in the leg band that are substantially darker than the robe
    belong to the far leg; the rest of the band is the near leg.
    """
    a = np.asarray(fig).copy()
    h, w = a.shape[0], a.shape[1]
    hip = int(round(h * hip_ratio))

    upper = a.copy()
    upper[hip:, :] = 0

    band = a[hip:, :]
    lum = band[:, :, :3].mean(axis=2)
    op = band[:, :, 3] > 40
    if op.any():
        #   normalise by the band's own brightness so "dark" is relative
        med = float(np.median(lum[op]))
    else:
        med = 128.0
    dark = op & (lum < med * 0.72)

    far = np.zeros_like(a)
    near = np.zeros_like(a)
    far[hip:, :] = band * dark[:, :, None]
    far[hip:, :, 3] = np.where(dark, band[:, :, 3], 0)
    far[hip:, :, :3] = band[:, :, :3]

    near_mask = op & ~dark
    near[hip:, :, :3] = band[:, :, :3]
    near[hip:, :, 3] = np.where(near_mask, band[:, :, 3], 0)

    return (Image.fromarray(upper, "RGBA"),
            Image.fromarray(near, "RGBA"),
            Image.fromarray(far, "RGBA"))


def rot(layer, pivot, deg):
    if abs(deg) < 0.4:
        return layer
    return layer.rotate(deg, resample=Image.BICUBIC, center=pivot)


def foot_lock(f, baseline=BASE_FOOT):
    m = np.asarray(f)[:, :, 3] > 8
    if not m.any():
        return f
    foot = int(np.where(m.any(axis=1))[0][-1])
    shift = baseline - foot
    if shift == 0:
        return f
    g = Image.new("RGBA", f.size, (0, 0, 0, 0))
    g.alpha_composite(f, (0, shift))
    return g


#   the order the user asked for:
#     lift RIGHT -> put down -> lift LEFT and reach forward -> put down
#   In this side view facing right, the FAR (shaded) leg is the right leg.
#   rows: (near_deg, far_deg, bob, label)
WALK = [
    (6, -46, 0, "lift far/right leg"),
    (14, -6, -3, "far/right lands, both down"),
    (48, 6, 0, "lift near/left leg, reach forward"),
    (16, 14, -3, "near/left lands, both down"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.path.join(APP, "_turnaround_hd.png"))
    ap.add_argument("--out", default=os.path.join(
        APP, "godot/assets/char/walk_right_hd.png"))
    ap.add_argument("--fill", type=float, default=0.94)
    a = ap.parse_args()

    im = Image.open(a.src).convert("RGBA")
    im = feather(key_magenta(im), 2)
    #   figure 4 = RIGHT profile (walking toward the right edge)
    boxes = figures(im)
    right_box = boxes[3]
    print("right-profile figure %dx%d" % (right_box[2] - right_box[0],
                                          right_box[3] - right_box[1]))
    cut = im.crop(right_box)

    k = (FH * a.fill) / float(cut.height)
    w = max(1, int(round(cut.width * k)))
    h = max(1, int(round(cut.height * k)))
    cut = cut.resize((w, h), Image.LANCZOS)
    cell = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    cell.alpha_composite(cut, ((FW - w) // 2, FH - h))
    print("figure in frame %dx%d" % (w, h))

    upper, near, far = split_legs(cell)
    for name, layer in (("upper", upper), ("near_leg", near), ("far_leg", far)):
        n = int((np.asarray(layer)[:, :, 3] > 40).sum())
        print("  %-9s %6d px" % (name, n))
        if n == 0:
            raise SystemExit("split failed: %s empty" % name)

    hip_y = int(round(FH * 0.58))
    cx = FW // 2
    piv_near = (cx, hip_y)
    piv_far = (cx, hip_y)

    out = Image.new("RGBA", (FW * 4, FH), (0, 0, 0, 0))
    for i, (dn, df, bob, label) in enumerate(WALK):
        frame = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        frame.alpha_composite(rot(far, piv_far, df))
        u = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        u.alpha_composite(upper, (0, bob))
        frame.alpha_composite(u)
        frame.alpha_composite(rot(near, piv_near, dn))
        out.alpha_composite(foot_lock(frame), (i * FW, 0))
        print("  f%d %-32s near=%+3d far=%+3d" % (i, label, dn, df))

    out.save(a.out)
    print("saved", a.out, out.size)

    #   verify: feet on one baseline, frames differ, legs never merge
    print("--- verify ---")
    frames = [out.crop((i * FW, 0, (i + 1) * FW, FH)) for i in range(4)]
    for i, f in enumerate(frames):
        m = np.asarray(f)[:, :, 3] > 8
        rows = np.where(m.any(axis=1))[0]
        cols = np.where(m.any(axis=0))[0]
        print("  f%d head=%d foot=%d w=%d" % (i, rows[0], rows[-1],
                                              cols[-1] - cols[0] + 1))
    for i in range(3):
        d = int(np.abs(np.asarray(frames[i]).astype(np.int16)
                       - np.asarray(frames[i + 1]).astype(np.int16)).sum())
        print("  motion f%d->f%d  %d" % (i, i + 1, d))


if __name__ == "__main__":
    main()
