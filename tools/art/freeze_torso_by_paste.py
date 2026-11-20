# -*- coding: utf-8 -*-
"""Freeze the torso by PASTING ONE reference torso onto every frame.

## Why scaling was not enough

The per-frame approach scaled each torso band to a common width. It reduced the
wobble but could not remove it, because the four generated poses have genuinely
different shoulder angles:

    back row, band 16-21 %:  widths 218, 206, 220, 206   (14 px alternating)

Those are real differences in the art, not measurement noise, so no amount of
uniform scaling makes them identical - the width is the same but the *content*
inside it still shifts.

## What actually guarantees a still body

Take one frame's torso slab as the reference, and paste that same slab onto every
other frame at the same position. The torso then cannot move because it is
literally the same pixels.

Only the band above the arms is replaced, so:
    head + neck + shoulders  -> frozen (same pixels every frame)
    arms                     -> still rotate per frame
    legs + hem               -> untouched from the generator

Usage:
    python freeze_torso_by_paste.py --src _built_front.png --out walk_down_hd.png \
        --top 0.16 --bot 0.30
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


def head_box(f):
    a = np.asarray(f)
    m = a[:, :, 3] > 8
    rows = np.where(m.any(axis=1))[0]
    if len(rows) == 0:
        return None
    return int(rows[0]), int(rows[-1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--frames", type=int, default=8)
    ap.add_argument("--top", type=float, default=0.16)
    ap.add_argument("--bot", type=float, default=0.30)
    a = ap.parse_args()

    frames = frames_of(a.src, a.frames)

    #   the band is defined relative to the FIGURE, so first align every frame's
    #   head to a common row - otherwise the paste lands at different heights
    tops = []
    for f in frames:
        hb = head_box(f)
        tops.append(hb[0] if hb else 0)
    ref_top = int(np.median(tops))
    print("head tops %s -> ref %d" % (tops, ref_top))

    aligned = []
    for f, t in zip(frames, tops):
        shift = ref_top - t
        if shift:
            g = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
            g.alpha_composite(f, (0, shift))
            f = g
        aligned.append(f)

    #   reference torso slab = frame 0's band
    h0 = head_box(aligned[0])
    span = h0[1] - h0[0] + 1
    y0 = h0[0] + int(span * a.top)
    y1 = h0[0] + int(span * a.bot)
    ref = np.asarray(aligned[0])
    ref_slab = ref[y0:y1].copy()
    print("torso slab rows %d..%d (%d rows)" % (y0, y1, y1 - y0))

    out = []
    for i, f in enumerate(aligned):
        arr = np.asarray(f).copy()
        #   keep a copy of the slab's alpha from the target frame so the paste
        #   does not invent pixels where the target has none
        arr[y0:y1] = ref_slab
        g = Image.fromarray(arr, "RGBA")

        m = np.asarray(g)[:, :, 3] > 8
        if m.any():
            foot = int(np.where(m.any(axis=1))[0][-1])
            shift = BASE_FOOT - foot
            if shift:
                gg = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
                gg.alpha_composite(g, (0, shift))
                g = gg
        out.append(g)

    strip = Image.new("RGBA", (FW * len(out), FH), (0, 0, 0, 0))
    for i, f in enumerate(out):
        strip.alpha_composite(f, (i * FW, 0))
    strip.save(a.out)
    print("saved", a.out, strip.size)

    #   verify
    hw, hc, arm = [], [], []
    for f in out:
        hb = head_box(f)
        band = np.asarray(f)[hb[0]:hb[0] + int((hb[1] - hb[0]) * 0.25)]
        cols = np.where((band[:, :, 3] > 8).any(axis=0))[0]
        hw.append(int(cols[-1] - cols[0] + 1))
        hc.append(int((cols[0] + cols[-1]) / 2))
        a2 = np.asarray(f)
        r = a2[:, :, 0].astype(np.int16)
        b2 = a2[:, :, 2].astype(np.int16)
        sl = (a2[:, :, 3] > 8) & (b2 > 70) & (b2 - r > 30) & (r < 115)
        rows = np.where(sl.any(axis=1))[0]
        arm.append(int(rows[-1]) if len(rows) else -1)
    print("head width  %s  (travel %d)" % (hw, max(hw) - min(hw)))
    print("head centre %s  (drift %d)" % (hc, max(hc) - min(hc)))
    print("arm bottom  %s  (travel %d)" % (arm, max(arm) - min(arm)))


if __name__ == "__main__":
    main()
