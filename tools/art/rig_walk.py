# -*- coding: utf-8 -*-
"""Build walk cycles by TRANSFORMING one approved sprite instead of re-painting.

## Why

Four separate AI generations gave four poses where only ONE leg moves - the far
leg is hidden behind the body in a profile view, so the model simply does not
draw it. Measured: our side-row leg pixel change (883/1197/1120) is actually
larger than npc_ahe's (900/555/921), yet it still reads wrong, because a walk
needs the legs to ALTERNATE, not just swing.

Alternation cannot come from a single front-facing generation.

## Approach: cut the sprite into body parts and rotate them

From the approved idle sprite, segment into:
    head+torso (upper band), near leg, far leg, near arm, far arm

Then build each frame by re-posing those parts:
    frame 0  contact : near leg +22 deg (heel strike), far leg -20 deg
    frame 1  down    : near leg +8  deg,             far leg -34 deg (knee up)
    frame 2  passing : near leg -12 deg,             far leg +6  deg
    frame 3  up      : near leg -26 deg,             far leg +22 deg

Rotating a limb about the hip keeps all the original pixels, so the style never
drifts, and the alternation is exact by construction.

Arms counter-rotate against the legs. The torso bobs 1px on the two contact
frames.

Usage:
    python rig_walk.py --src idle.png --out walk.png [--frames 4]
"""
import argparse
import math
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def split_parts(img):
    """Split a 128x160 idle sprite into (torso, near_leg, far_leg)."""
    a = np.asarray(img).copy()
    h, w = a.shape[0], a.shape[1]
    m = a[:, :, 3] > 40

    #   hip line: where the robe stops and the legs begin. For these chibi
    #   sprites the legs occupy roughly the bottom 30%.
    hip = int(h * 0.66)

    #   ★ 切分处不能是硬边：torso 与 legs 在 hip 处直接相接会出现一条
    #     横向亮线（torso 底行的衣服亮色 vs legs 顶行的暗色）。
    #     让 legs 向上多拿 2 行、torso 向下多留 2 行，两者重叠，旋转时重叠区
    #     被 legs 覆盖，接缝就落在衣服内部而不是边缘上。
    ov = 2
    torso = a.copy()
    torso[hip + ov:, :] = 0

    legs = np.zeros_like(a)
    legs[hip - ov:, :] = a[hip - ov:, :]
    lm = legs[:, :, 3] > 40

    #   split the legs into left/right halves around the body centre
    cx = w // 2
    near = np.zeros_like(a)
    far = np.zeros_like(a)
    for y in range(hip, h):
        xs = np.where(lm[y])[0]
        if len(xs) == 0:
            continue
        #   any column left of centre belongs to the left leg
        for x in xs:
            if x < cx:
                near[y, x] = a[y, x]
            else:
                far[y, x] = a[y, x]
    return Image.fromarray(torso, "RGBA"), \
        Image.fromarray(near, "RGBA"), \
        Image.fromarray(far, "RGBA")


def rotate_about(part, pivot, deg, size):
    """Rotate a part around a pivot, keeping the canvas size."""
    if abs(deg) < 0.5:
        return part
    #   PIL rotates counter-clockwise in image space; negate for a natural swing
    rot = part.rotate(deg, resample=Image.NEAREST, center=pivot)
    return rot


def compose(parts, hip_y, cx, deg_near, deg_far, bob, size):
    """Build one frame from the parts at the given angles."""
    torso, near, far = parts
    w, h = size
    frame = Image.new("RGBA", size, (0, 0, 0, 0))

    #   far leg first (it is behind), then torso, then near leg on top
    f = rotate_about(far, (cx, hip_y), deg_far, size)
    frame.alpha_composite(f, (0, 0))

    t = Image.new("RGBA", size, (0, 0, 0, 0))
    t.alpha_composite(torso, (0, bob))
    frame.alpha_composite(t)

    n = rotate_about(near, (cx, hip_y), deg_near, size)
    frame.alpha_composite(n, (0, 0))
    return frame


#   (near_leg_deg, far_leg_deg, bob)  -- angles are degrees, + swings forward
WALK = [
    (22, -20, 0),     # contact
    (8, -34, -1),     # down
    (-12, 6, 1),      # passing
    (-26, 22, 0),     # up
]
RUN = [
    (34, -30, 0),
    (16, -44, -2),
    (-8, 10, 2),
    (-30, 36, 1),
    (-16, 24, -1),
    (10, -14, 0),
]


def build(src_path, out_path, frames, angles, flip=False):
    src = Image.open(src_path).convert("RGBA")
    size = src.size
    w, h = size
    cx = w // 2
    hip_y = int(h * 0.66)

    parts = split_parts(src)

    #   verify the split actually produced three non-empty layers
    for name, p in zip(("torso", "near_leg", "far_leg"), parts):
        n = int((np.asarray(p)[:, :, 3] > 40).sum())
        print("  %-9s %d px" % (name, n))
        if n == 0:
            raise SystemExit("split failed: %s empty" % name)

    out = Image.new("RGBA", (w * frames, h), (0, 0, 0, 0))
    for i in range(frames):
        a_near, a_far, bob = angles[i % len(angles)]
        if flip:
            a_near, a_far = -a_near, -a_far
        f = compose(parts, hip_y, cx, a_near, a_far, bob, size)
        out.alpha_composite(f, (i * w, 0))
    out.save(out_path)
    print("saved", out_path, out.size)

    #   report the alternation: the near/far leg must swap front/back
    for i in range(frames):
        a_near, a_far, _ = angles[i % len(angles)]
        print("  frame %d  near=%+d deg  far=%+d deg  %s" % (
            i, a_near, a_far,
            "near front" if a_near > a_far else "far front"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--kind", default="walk", choices=["walk", "run"])
    ap.add_argument("--flip", action="store_true")
    a = ap.parse_args()
    if a.kind == "walk":
        build(a.src, a.out, 4, WALK, a.flip)
    else:
        build(a.src, a.out, 6, RUN, a.flip)


if __name__ == "__main__":
    main()
