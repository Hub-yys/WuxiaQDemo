# -*- coding: utf-8 -*-
"""Add arm swing to a front-view walk strip by rotating the arms programmatically.

## Why this is needed

MiniMax H3 cannot draw arm swing in a front view. Measured on two generations
that both asked for it in bold terms: the arm silhouette was identical in 7 of 8
frames (left arm bottom edge at the same y every time). In a front view the
forearm travels along the camera axis, so its on-screen shape barely changes -
the model has no signal to learn from, and it simply freezes the arms.

Side views are fine, because there the swing becomes lateral motion.

## What this does

1. Split the figure into three parts by a horizontal band at the shoulder and
   two vertical cuts at the torso edges:
       torso | left arm | right arm
   The arms are the outermost columns above the hem, which for this robe is the
   wide indigo sleeve - a big, flat, high-contrast shape, ideal for rotation.
2. Swing the arms about a shoulder pivot, opposite to each other, phase-linked
   to the leg cycle already baked into the strip.
3. Recompose, keeping the feet locked.

Angles are small (about +-12 deg) because a front-view swing foreshortens: a big
rotation would look like flapping, not walking.

Usage:
    python add_arm_swing.py --src walk_down_hd.png --out walk_down_arms.png
"""
import argparse

import numpy as np
from PIL import Image

FW, FH = 384, 512
BASE_FOOT = FH - 1


def frames_of(path, n=8):
    im = Image.open(path).convert("RGBA")
    w = im.width // n
    return [im.crop((i * w, 0, (i + 1) * w, im.height)) for i in range(n)]


def split_arms(f, shoulder_ratio=0.32, hem_ratio=0.62):
    """Return (torso, left_arm, right_arm) using the widest column bands.

    The sleeves of this outfit are the two outermost vertical slabs between the
    shoulder line and the hem line - they are the only part of the silhouette
    that sticks out sideways there.
    """
    a = np.asarray(f).copy()
    h, w = a.shape[0], a.shape[1]
    m = a[:, :, 3] > 40
    y0 = int(h * shoulder_ratio)
    y1 = int(h * hem_ratio)

    #   per-row silhouette edges inside the arm band
    lefts, rights = [], []
    for y in range(y0, y1):
        xs = np.where(m[y])[0]
        if len(xs):
            lefts.append(xs[0])
            rights.append(xs[-1])
    if not lefts:
        return f, None, None
    lx = int(np.median(lefts))
    rx = int(np.median(rights))

    #   sleeve width: about 18% of the body span, clamped to something sane
    body_w = rx - lx + 1
    sleeve = max(8, int(round(body_w * 0.20)))

    left_mask = np.zeros_like(m)
    right_mask = np.zeros_like(m)
    for y in range(y0, y1):
        xs = np.where(m[y])[0]
        if not len(xs):
            continue
        l0 = xs[0]
        r1 = xs[-1]
        left_mask[y, l0:min(l0 + sleeve, w)] = m[y, l0:min(l0 + sleeve, w)]
        right_mask[y, max(r1 - sleeve + 1, 0):r1 + 1] = m[y, max(r1 - sleeve + 1, 0):r1 + 1]

    torso = a.copy()
    torso[left_mask] = 0
    torso[right_mask] = 0

    left = np.zeros_like(a)
    left[left_mask] = a[left_mask]
    right = np.zeros_like(a)
    right[right_mask] = a[right_mask]

    return (Image.fromarray(torso, "RGBA"),
            Image.fromarray(left, "RGBA"),
            Image.fromarray(right, "RGBA"),
            (lx + sleeve // 2, y0),      # left shoulder pivot
            (rx - sleeve // 2, y0))      # right shoulder pivot


def rot(layer, pivot, deg):
    if layer is None or abs(deg) < 0.4:
        return layer
    return layer.rotate(deg, resample=Image.BICUBIC, center=pivot)


def foot_lock(f, baseline=BASE_FOOT):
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


#   swing amplitude in degrees, one entry per frame; the two arms are opposite.
#   The sign flips halfway so the swing follows the leg cycle.
SWING = [10, 6, 0, -6, -10, -6, 0, 6]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--frames", type=int, default=8)
    ap.add_argument("--amp", type=float, default=1.0)
    a = ap.parse_args()

    frames = frames_of(a.src, a.frames)
    out = []
    for i, f in enumerate(frames):
        torso, left, right, piv_l, piv_r = split_arms(f)
        if left is None:
            out.append(f)
            continue
        d = SWING[i % len(SWING)] * a.amp
        #   left arm forward = rotate one way, right arm the other
        frame = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        frame.alpha_composite(torso)
        frame.alpha_composite(rot(right, piv_r, d))
        frame.alpha_composite(rot(left, piv_l, -d))
        out.append(foot_lock(frame))
        ln = int((np.asarray(left)[:, :, 3] > 40).sum())
        rn = int((np.asarray(right)[:, :, 3] > 40).sum())
        if i == 0:
            print("  sleeve pixels: left %d  right %d  pivots %s %s" % (
                ln, rn, piv_l, piv_r))
        print("  f%d swing %+5.1f deg" % (i, d))

    strip = Image.new("RGBA", (FW * len(out), FH), (0, 0, 0, 0))
    for i, f in enumerate(out):
        strip.alpha_composite(f, (i * FW, 0))
    strip.save(a.out)
    print("saved", a.out, strip.size)


if __name__ == "__main__":
    main()
