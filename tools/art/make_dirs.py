# -*- coding: utf-8 -*-
"""Make a plain 4-direction sprite sheet from generated art. No rigging, no rig.

The requirement was never frame-by-frame walking - it was **the right picture
for each facing direction**:

    moving down  -> front view
    moving left  -> side view facing left
    moving right -> side view facing right
    moving up    -> back view

So: pick the most "standing" frame from each generated row, use it as that
direction's image, and let the engine move the sprite. A subtle 2-frame bob is
optional and is applied by the engine (sprite offset), not baked into art.

Picking "most standing": the legs closest together (smallest leg width /
fewest separate leg blobs), because the walk rows were generated with a stride.

Usage:
    python make_dirs.py
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image

FW, FH = 128, 160
BASE_FOOT = 158
APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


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


def leg_stats(f, hip_ratio=0.66):
    """Return (leg_width, blob_count) - smaller/closer means more "standing"."""
    a = np.asarray(f)
    m = a[:, :, 3] > 8
    h = a.shape[0]
    leg = m[int(h * hip_ratio):, :]
    cols = leg.any(axis=0)
    xs = np.where(cols)[0]
    width = int(xs[-1] - xs[0] + 1) if len(xs) else 0
    runs = 0
    x = 0
    w = a.shape[1]
    while x < w:
        if not cols[x]:
            x += 1
            continue
        runs += 1
        while x < w and cols[x]:
            x += 1
    return width, runs


def pick_standing(sheet_path):
    """Pick the frame in a row whose legs are closest together."""
    im = Image.open(sheet_path).convert("RGBA")
    best = None
    for c in range(4):
        f = foot_lock(im.crop((c * FW, 0, (c + 1) * FW, FH)))
        w, runs = leg_stats(f)
        #   prefer fewer blobs (legs together), then narrower
        score = (runs, w)
        print("    frame %d  leg_w=%2d blobs=%d" % (c, w, runs))
        if best is None or score < best[0]:
            best = (score, f, c)
    print("  -> picked frame %d" % best[2])
    return best[1]


def quantize_rows(rows, colors=32):
    strip = Image.new("RGBA", (FW, FH * len(rows)), (0, 0, 0, 0))
    for r, f in enumerate(rows):
        strip.alpha_composite(f, (0, r * FH))
    q = strip.convert("RGB").quantize(colors=colors, method=Image.MEDIANCUT,
                                      dither=Image.Dither.NONE)
    pal = np.array(q.getpalette()[:colors * 3], np.int32).reshape(-1, 3)
    ids = np.asarray(q).astype(np.int32)
    a = np.asarray(strip).copy()
    a[:, :, :3] = pal[ids]
    strip = Image.fromarray(a, "RGBA")
    return [strip.crop((0, r * FH, FW, (r + 1) * FH)) for r in range(len(rows))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--front", default=os.path.join(APP, "_walk3_sheet.png"))
    ap.add_argument("--side", default=os.path.join(APP, "_walk3_side_sheet.png"))
    ap.add_argument("--back", default=os.path.join(APP, "_walk3_back_sheet.png"))
    ap.add_argument("--out-dir", default=os.path.join(APP, "godot/assets/char"))
    ap.add_argument("--colors", type=int, default=32)
    a = ap.parse_args()

    print("front:");  f_down = pick_standing(a.front)
    print("side:");   f_left = pick_standing(a.side)
    print("back:");   f_up = pick_standing(a.back)
    f_right = f_left.transpose(Image.FLIP_LEFT_RIGHT)

    rows = quantize_rows([f_down, f_left, f_right, f_up], a.colors)

    #   4 columns: hold the same pose. Column 2 dips 1px so the engine can use a
    #   cheap 4-frame "breathing" cycle if desired - still one drawn frame.
    sheet = Image.new("RGBA", (FW * 4, FH * 4), (0, 0, 0, 0))
    for r in range(4):
        for c in range(4):
            f = rows[r]
            if c == 2:
                g = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
                g.alpha_composite(f, (0, 1))
                f = g
            sheet.alpha_composite(f, (c * FW, r * FH))
    p = os.path.join(a.out_dir, "player_shenqingya.png")
    sheet.save(p)
    print("saved", p, sheet.size)

    #   run sheet: same images, 6 columns (engine expects 6 for run)
    rsheet = Image.new("RGBA", (FW * 6, FH * 4), (0, 0, 0, 0))
    for r in range(4):
        for c in range(6):
            f = rows[r]
            if c in (2, 5):
                g = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
                g.alpha_composite(f, (0, 1))
                f = g
            rsheet.alpha_composite(f, (c * FW, r * FH))
    p2 = os.path.join(a.out_dir, "player_shenqingya_run.png")
    rsheet.save(p2)
    print("saved", p2, rsheet.size)

    #   idle sheet: identical, so a stop clearly reads as standing
    sheet.save(os.path.join(a.out_dir, "player_shenqingya_idle.png"))
    print("saved idle")

    print("--- verify ---")
    for r, name in enumerate(("down", "left", "right", "up")):
        f = rows[r]
        w, runs = leg_stats(f)
        m = np.asarray(f)[:, :, 3] > 8
        feet = int(np.where(m.any(axis=1))[0][-1]) if m.any() else -1
        print("  %-6s leg_w=%2d blobs=%d foot=%d" % (name, w, runs, feet))


if __name__ == "__main__":
    main()
