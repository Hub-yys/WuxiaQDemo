# -*- coding: utf-8 -*-
"""Idle animation for the FRONT view only - 2 frames, per the 2D sprite standard.

## What the reference skill says

    「待机动画只需 2 帧（微幅上下浮动 1~2px），开销极低、观感提升明显」
    「帧率：待机 3~4 fps」

So idle is: one approved standing drawing, plus a second frame where the upper
body sits 1-2px lower. Two frames, nothing else. No four-direction rows, no
generated breathing sequences, no per-frame width normalisation.

## Feet stay planted

The float is applied to the upper body only. The hips and legs are copied
unchanged, with a 2-row overlap so the seam hides inside the robe. If the whole
frame moved, the boots would slide off the ground.

## Output

`idle_front.png` - 256x160, two 128x160 frames:
    frame 0  neutral
    frame 1  upper body 1 px lower (breathing out)

Usage:
    python make_idle_2f.py
"""
import argparse
import os

import numpy as np
from PIL import Image

FW, FH = 128, 160
APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def upper_shift(f, dy, hip_y=96, overlap=2):
    """Move only the part above `hip_y`; the legs stay exactly in place."""
    if dy == 0:
        return f
    a = np.asarray(f)
    upper = a.copy()
    upper[hip_y + overlap:, :] = 0
    lower = np.zeros_like(a)
    lower[max(0, hip_y - overlap):, :] = a[max(0, hip_y - overlap):, :]

    out = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    out.alpha_composite(Image.fromarray(lower, "RGBA"))
    u = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    u.alpha_composite(Image.fromarray(upper, "RGBA"), (0, dy))
    out.alpha_composite(u)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.path.join(
        APP, "godot/assets/char/player_shenqingya.png"))
    ap.add_argument("--out", default=os.path.join(
        APP, "godot/assets/char/idle_front.png"))
    ap.add_argument("--dy", type=int, default=1, help="pixels the chest drops")
    a = ap.parse_args()

    sheet = Image.open(a.src).convert("RGBA")
    #   row 0 = front (down). Column 0 is the approved standing pose.
    front = sheet.crop((0, 0, FW, FH))

    f0 = front
    f1 = upper_shift(front, a.dy)

    out = Image.new("RGBA", (FW * 2, FH), (0, 0, 0, 0))
    out.alpha_composite(f0, (0, 0))
    out.alpha_composite(f1, (FW, 0))
    out.save(a.out)
    print("saved", a.out, out.size, "= 2 frames, dy=%d" % a.dy)

    #   verify: legs identical, chest differs, feet on the same baseline
    for name, f in (("frame0", f0), ("frame1", f1)):
        m = np.asarray(f)[:, :, 3] > 8
        rows = np.where(m.any(axis=1))[0]
        print("  %s head_y=%d foot_y=%d" % (name, rows[0], rows[-1]))

    a0 = np.asarray(f0)[:, :, :]
    a1 = np.asarray(f1)[:, :, :]
    legs_same = np.array_equal(a0[100:, :], a1[100:, :])
    changed = int(np.abs(a0.astype(np.int16) - a1.astype(np.int16)).sum())
    print("  legs identical: %s   total pixel delta: %d" % (legs_same, changed))


if __name__ == "__main__":
    main()
