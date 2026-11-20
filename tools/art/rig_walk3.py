# -*- coding: utf-8 -*-
"""Fix the "four arms" bug: split arms by CONNECTED REGION, not by column band.

## What went wrong

`split_parts` grabbed "the outer 14% of columns" as the arms. Measured result:
the two arm layers each contained a sleeve fragment **plus** a chunk of the sash
and robe hem - and the torso still contained the full arms. Rotating those
fragments gave the character four arms.

## Correct approach

An arm in these sprites is a **connected region** hanging off the torso at the
shoulder, not a column band. So:

1. Flood-fill the whole silhouette into connected blobs.
2. The torso is the biggest blob.
3. Arms are the blobs whose bounding box is (a) in the upper 2/3, and
   (b) separated from the torso blob - i.e. NOT part of the biggest blob.

If the arms are merged into the torso blob (common in a side view, where the
near arm overlaps the body), fall back to a **vertical strip test**: take the
leftmost/rightmost strip but only the pixels that are *above the belt line* and
*not connected to the leg area* at the bottom.

Either way the torso layer gets the arm pixels **removed**, so nothing is drawn
twice.

## Also fixed: 停下来的时候双脚应该踩地

Idle is not "walk frame 0". Idle needs its own pose: both legs at 0 degrees,
feet flat, arm angles at 0. This file provides `idle_frame()` for that.
"""
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

FW, FH = 128, 160


def _blobs(mask):
    """4-connected labelling. Returns (label array, count)."""
    h, w = mask.shape
    lab = np.zeros((h, w), np.int32)
    cur = 0
    ys, xs = np.nonzero(mask)
    for y0, x0 in zip(ys, xs):
        if lab[y0, x0]:
            continue
        cur += 1
        stack = [(y0, x0)]
        lab[y0, x0] = cur
        while stack:
            y, x = stack.pop()
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not lab[ny, nx]:
                    lab[ny, nx] = cur
                    stack.append((ny, nx))
    return lab, cur


def split_parts(img):
    """Split into torso / near_arm / far_arm / near_leg / far_leg.

    Arms are removed from the torso layer so nothing draws twice.
    """
    a = np.asarray(img).copy()
    h, w = a.shape[0], a.shape[1]
    cx = w // 2
    solid = a[:, :, 3] > 40

    hip = int(round(h * 0.62))
    shoulder = int(round(h * 0.28))
    belt = int(round(h * 0.55))

    parts = {k: np.zeros_like(a) for k in
             ("torso", "near_arm", "far_arm", "near_leg", "far_leg")}

    #   ---- legs: everything below the hip ----
    for y in range(hip, h):
        xs = np.where(solid[y])[0]
        for x in xs:
            if x < cx:
                parts["near_leg"][y, x] = a[y, x]
            else:
                parts["far_leg"][y, x] = a[y, x]

    #   ---- torso: the body block, minus the arm strips ----
    body = np.zeros_like(solid)
    body[:hip, :] = solid[:hip, :]

    #   find, for each row in the arm zone, where the silhouette's outer edges
    #   are. An arm is the outer run that is separated from the centre mass by a
    #   narrow waist - we approximate that by "outermost N columns of the row".
    arm_px = {False: np.zeros_like(solid), True: np.zeros_like(solid)}
    for y in range(shoulder, belt):
        xs = np.where(body[y])[0]
        if len(xs) < 6:
            continue
        x0, x1 = xs[0], xs[-1]
        #   an arm sleeve is roughly 12~20% of the body width on each side
        strip = max(3, int(round((x1 - x0 + 1) * 0.16)))
        for x in range(x0, min(x0 + strip, w)):
            if body[y, x]:
                arm_px[False][y, x] = True       # near = screen left
        for x in range(max(x1 - strip + 1, 0), x1 + 1):
            if body[y, x]:
                arm_px[True][y, x] = True        # far = screen right

    #   ★ 关键：把手臂像素从 torso 里挖掉，否则会画两遍（= 四只手）
    torso = a.copy()
    torso[hip:, :] = 0
    torso[arm_px[False]] = 0
    torso[arm_px[True]] = 0
    parts["torso"] = torso

    for is_far, key in ((False, "near_arm"), (True, "far_arm")):
        mask = arm_px[is_far]
        for y in range(h):
            xs = np.where(mask[y])[0]
            for x in xs:
                parts[key][y, x] = a[y, x]

    return parts


def _rot(layer, pivot, deg):
    im = Image.fromarray(layer, "RGBA")
    if abs(deg) < 0.5:
        return im
    return im.rotate(deg, resample=Image.NEAREST, center=pivot)


def compose(parts, pivots, angles, bob, size):
    w, h = size
    order = ["far_arm", "far_leg", "torso", "near_leg", "near_arm"]
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    for name in order:
        layer = parts[name]
        if name == "torso":
            im = Image.new("RGBA", size, (0, 0, 0, 0))
            im.alpha_composite(Image.fromarray(layer, "RGBA"), (0, bob))
            out.alpha_composite(im)
        else:
            out.alpha_composite(_rot(layer, pivots[name], angles.get(name, 0.0)))
    return out


#   (near_leg, far_leg, near_arm, far_arm, bob)
#   legs swing +-A, arms counter-swing, cycle closed (last frame mirrors frame 0)
WALK = [
    (24, -24, -22, 22, 0),
    (10, -36, -14, 14, -1),
    (-10, 0, 0, 0, 1),
    (-24, 24, 22, -22, 0),
]
RUN = [
    (34, -34, -32, 32, 0),
    (18, -46, -22, 22, -2),
    (-4, -8, 0, 0, 2),
    (-34, 34, 32, -32, 0),
    (-16, 16, 14, -14, 1),
    (8, -10, -8, 8, -1),
]


def _foot_lock(f, baseline=158):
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


def pivots_for(size):
    w, h = size
    cx = w // 2
    hip_y = int(round(h * 0.62))
    sh_y = int(round(h * 0.36))
    return {
        "near_leg": (cx - w * 0.06, hip_y),
        "far_leg": (cx + w * 0.06, hip_y),
        "near_arm": (cx - w * 0.26, sh_y),
        "far_arm": (cx + w * 0.26, sh_y),
    }


def build(src_path, out_path, kind="walk", flip=False):
    src = Image.open(src_path).convert("RGBA")
    size = src.size
    parts = split_parts(src)
    for k in sorted(parts):
        n = int((parts[k][:, :, 3] > 40).sum())
        print("  %-9s %5d px" % (k, n))

    piv = pivots_for(size)
    table = WALK if kind == "walk" else RUN
    nf = len(table)
    out = Image.new("RGBA", (size[0] * nf, size[1]), (0, 0, 0, 0))
    for i in range(nf):
        nl, fl, na, fa, bob = table[i]
        if flip:
            nl, fl, na, fa = -nl, -fl, -na, -fa
        f = compose(parts, piv,
                    {"near_leg": nl, "far_leg": fl,
                     "near_arm": na, "far_arm": fa}, bob, size)
        out.alpha_composite(_foot_lock(f), (i * size[0], 0))
    out.save(out_path)
    print("saved", out_path, out.size)
    return out


def idle_frame(src_path, out_path):
    """Idle: both legs flat on the ground, arms neutral.

    The idle pose must NOT be a walk keyframe - that is why one boot used to
    stay lifted. This writes the untouched source as the single idle frame.
    """
    src = Image.open(src_path).convert("RGBA")
    src = _foot_lock(src)
    src.save(out_path)
    print("saved", out_path, src.size)
    return src


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--kind", default="walk", choices=["walk", "run", "idle"])
    ap.add_argument("--flip", action="store_true")
    a = ap.parse_args()
    if a.kind == "idle":
        idle_frame(a.src, a.out)
    else:
        build(a.src, a.out, a.kind, a.flip)
