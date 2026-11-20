# -*- coding: utf-8 -*-
"""Stop rigging arms. Ask the generator for arms that swing, then rig only legs.

## Why

Mechanically rotating a sliced arm produced the "four arms" the user circled:
the arm layer is a **broken shape** (upper sleeve + a detached hand below the
sash), so rotating it about the shoulder swings two disconnected pieces, and
the torso still shows the original arm silhouette. There is no clean way to fix
that at 128x160 - the arm is only ~3 px wide and the hand is 4 px.

## Split of responsibilities

* **Legs**: rigged (alternation is a structural fact the generator gets wrong).
* **Arms**: generated. `gen_cycle.py` already asks for "arms swing opposite to
  the legs", and in the front/back rows it does produce different arm positions.
  For the side row we generate a dedicated arm-swing pass and keep it.

So this file only rigs the LEGS (as before, which worked) and takes the arms
straight from the generated art.

Usage:
    python build_final.py
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

FW, FH = 128, 160
BASE_FOOT = 158
APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ---------------------------------------------------------------- leg rig
def split_legs(img):
    """Return (body_without_legs, near_leg, far_leg).

    Only legs are split. Arms stay in `body` and come from the generated art.
    An overlap band of 2 rows hides the horizontal seam.
    """
    a = np.asarray(img).copy()
    h, w = a.shape[0], a.shape[1]
    cx = w // 2
    hip = int(round(h * 0.62))
    ov = 2

    body = a.copy()
    body[hip + ov:, :] = 0

    near = np.zeros_like(a)
    far = np.zeros_like(a)
    for y in range(hip - ov, h):
        xs = np.where(a[y, :, 3] > 40)[0]
        for x in xs:
            if x < cx:
                near[y, x] = a[y, x]
            else:
                far[y, x] = a[y, x]
    return Image.fromarray(body, "RGBA"), \
        Image.fromarray(near, "RGBA"), \
        Image.fromarray(far, "RGBA")


def _rot(layer, pivot, deg):
    if abs(deg) < 0.5:
        return layer
    return layer.rotate(deg, resample=Image.NEAREST, center=pivot)


def _foot_lock(f, baseline=BASE_FOOT):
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


#   closed leg cycles: + = forward, the last frame mirrors the first
WALK_LEGS = [(24, -24, 0), (10, -36, -1), (-10, 0, 1), (-24, 24, 0)]
RUN_LEGS = [(34, -34, 0), (18, -46, -2), (-4, -8, 2),
            (-34, 34, 0), (-16, 16, 1), (8, -10, -1)]


def rig_legs(sheet_row, kind="walk", flip=False):
    """Rig the legs of every frame in `sheet_row`, keep the generated arms."""
    im = sheet_row
    n = 4 if kind == "walk" else 6
    frames = [im.crop((i * FW, 0, (i + 1) * FW, FH)) for i in range(n)]
    table = WALK_LEGS if kind == "walk" else RUN_LEGS

    out = Image.new("RGBA", (FW * n, FH), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        body, near, far = split_legs(f)
        nl, fl, bob = table[i % len(table)]
        if flip:
            nl, fl = -nl, -fl
        w, h = FW, FH
        cx = w // 2
        hip_y = int(round(h * 0.62))
        piv_n = (cx - w * 0.06, hip_y)
        piv_f = (cx + w * 0.06, hip_y)

        frame = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        frame.alpha_composite(_rot(far, piv_f, fl))
        b = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        b.alpha_composite(body, (0, bob))
        frame.alpha_composite(b)
        frame.alpha_composite(_rot(near, piv_n, nl))
        out.alpha_composite(_foot_lock(frame), (i * FW, 0))
    return out


def strip_frames(strip, n):
    return [_foot_lock(strip.crop((i * FW, 0, (i + 1) * FW, FH)))
            for i in range(n)]


def quantize_all(rows, colors=32):
    maxc = max(len(r) for r in rows)
    strip = Image.new("RGBA", (maxc * FW, FH * len(rows)), (0, 0, 0, 0))
    for r, frames in enumerate(rows):
        for c, f in enumerate(frames):
            strip.alpha_composite(f, (c * FW, r * FH))
    q = strip.convert("RGB").quantize(colors=colors, method=Image.MEDIANCUT,
                                      dither=Image.Dither.NONE)
    pal = np.array(q.getpalette()[:colors * 3], np.int32).reshape(-1, 3)
    ids = np.asarray(q).astype(np.int32)
    a = np.asarray(strip).copy()
    a[:, :, :3] = pal[ids]
    strip = Image.fromarray(a, "RGBA")
    out = []
    for r, frames in enumerate(rows):
        out.append([strip.crop((c * FW, r * FH, (c + 1) * FW, (r + 1) * FH))
                    for c in range(len(frames))])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=os.path.join(APP, "godot/assets/char"))
    ap.add_argument("--front", default=os.path.join(APP, "_walk3_sheet.png"))
    ap.add_argument("--front-run", default=os.path.join(APP, "_run_sheet.png"))
    ap.add_argument("--side", default=os.path.join(APP, "_walk3_side_sheet.png"))
    ap.add_argument("--back", default=os.path.join(APP, "_walk3_back_sheet.png"))
    ap.add_argument("--colors", type=int, default=32)
    a = ap.parse_args()

    #   ---- walk: legs rigged on top of the generated rows (arms preserved)
    down = strip_frames(Image.open(a.front).convert("RGBA"), 4)
    left_row = Image.open(a.side).convert("RGBA")
    up_row = Image.open(a.back).convert("RGBA")
    left = strip_frames(rig_legs(left_row, "walk"), 4)
    right = [f.transpose(Image.FLIP_LEFT_RIGHT) for f in left]
    up = strip_frames(rig_legs(up_row, "walk"), 4)

    rows = quantize_all([down, left, right, up], a.colors)
    sheet = Image.new("RGBA", (FW * 4, FH * 4), (0, 0, 0, 0))
    for r, frames in enumerate(rows):
        for c, f in enumerate(frames):
            sheet.alpha_composite(f, (c * FW, r * FH))
    p1 = os.path.join(a.out_dir, "player_shenqingya.png")
    sheet.save(p1)
    print("saved", p1, sheet.size)

    #   ---- run
    downr = strip_frames(Image.open(a.front_run).convert("RGBA"), 6)
    leftr = strip_frames(rig_legs(left_row, "run"), 6)
    rightr = [f.transpose(Image.FLIP_LEFT_RIGHT) for f in leftr]
    upr = strip_frames(rig_legs(up_row, "run"), 6)
    rrows = quantize_all([downr, leftr, rightr, upr], a.colors)
    rsheet = Image.new("RGBA", (FW * 6, FH * 4), (0, 0, 0, 0))
    for r, frames in enumerate(rrows):
        for c, f in enumerate(frames):
            rsheet.alpha_composite(f, (c * FW, r * FH))
    p2 = os.path.join(a.out_dir, "player_shenqingya_run.png")
    rsheet.save(p2)
    print("saved", p2, rsheet.size)


if __name__ == "__main__":
    main()
