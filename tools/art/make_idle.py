# -*- coding: utf-8 -*-
"""Add a real IDLE row: standing with both feet flat.

## The bug the user circled

When the player stops, the sprite showed walk frame 0 - legs apart, one boot
lifted. Idle must be its own pose: **both boots on the ground, arms neutral**.

## Why idle cannot be "walk frame 0"

Walk frame 0 is the CONTACT key - by definition one foot just landed and the
other is still trailing. Reusing it as idle is why a boot stayed in the air.

## What this does

Rigs an idle pose from the same five-part split, but with **all angles at 0**,
so the legs return to the upright stance. The arms keep whatever the generated
idle art has.

Outputs `player_shenqingya_idle.png`, a 4-column x 4-row sheet that player.gd
can use as a separate animation group if wanted; the test scene uses frame 0.

Usage:
    python make_idle.py
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_final as BF          # noqa: E402

FW, FH = 128, 160
APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE_FOOT = 158


def idle_from(img):
    """Upright stance: legs flat, no rotation, feet on the baseline."""
    body, near, far = BF.split_legs(img)
    frame = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    frame.alpha_composite(far)
    frame.alpha_composite(body)
    frame.alpha_composite(near)
    return BF._foot_lock(frame, BASE_FOOT)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--front", default=os.path.join(APP, "_walk3_sheet.png"))
    ap.add_argument("--side", default=os.path.join(APP, "_walk3_side_sheet.png"))
    ap.add_argument("--back", default=os.path.join(APP, "_walk3_back_sheet.png"))
    ap.add_argument("--out", default=os.path.join(APP, "godot/assets/char/player_shenqingya_idle.png"))
    ap.add_argument("--colors", type=int, default=32)
    a = ap.parse_args()

    srcs = [a.front, a.side, a.back]
    frames = []
    for p in srcs:
        row = Image.open(p).convert("RGBA")
        frames.append(idle_from(row.crop((0, 0, FW, FH))))
    left = frames[1]
    right = left.transpose(Image.FLIP_LEFT_RIGHT)
    rows = [frames[0], left, right, frames[2]]

    #   shared palette
    strip = Image.new("RGBA", (FW, FH * 4), (0, 0, 0, 0))
    for r, f in enumerate(rows):
        strip.alpha_composite(f, (0, r * FH))
    q = strip.convert("RGB").quantize(colors=a.colors, method=Image.MEDIANCUT,
                                      dither=Image.Dither.NONE)
    pal = np.array(q.getpalette()[:a.colors * 3], np.int32).reshape(-1, 3)
    ids = np.asarray(q).astype(np.int32)
    arr = np.asarray(strip).copy()
    arr[:, :, :3] = pal[ids]
    strip = Image.fromarray(arr, "RGBA")

    #   4 columns (hold the same pose) so the sheet matches the 4x4 layout
    sheet = Image.new("RGBA", (FW * 4, FH * 4), (0, 0, 0, 0))
    for r in range(4):
        f = strip.crop((0, r * FH, FW, (r + 1) * FH))
        for c in range(4):
            sheet.alpha_composite(f, (c * FW, r * FH))
    sheet.save(a.out)
    print("saved", a.out, sheet.size)

    for r, d in enumerate(("down", "left", "right", "up")):
        m = np.asarray(sheet.crop((0, r * FH, FW, (r + 1) * FH)))[:, :, 3] > 8
        feet = int(np.where(m.any(axis=1))[0][-1]) if m.any() else -1
        #   how many separate leg blobs -> 2 means the legs are apart
        leg = m[105:FH]
        cols = leg.any(axis=0)
        runs = 0
        x = 0
        while x < FW:
            if not cols[x]:
                x += 1
                continue
            runs += 1
            while x < FW and cols[x]:
                x += 1
        print("  %-6s foot=%d leg_blobs=%d" % (d, feet, runs))


if __name__ == "__main__":
    main()
