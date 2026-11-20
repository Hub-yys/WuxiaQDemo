# -*- coding: utf-8 -*-
"""Sample frames at the measured gait period instead of at even intervals.

## The measurement

Frame width tracks the stride: a narrow silhouette means the legs are together
(passing), a wide one means they are apart (contact). Scanning the clip gives

    frame  16  226 px   <- legs apart
    frame  40  170      <- closing
    frame  44  142      <- legs together
    frame  52  225      <- legs apart again
    frame  76  152
    frame  88  223      <- apart again

so one full cycle is about **36 frames** at 24 fps (1.5 s per stride pair).

Even sampling ignored that: it landed on whatever the phase happened to be, which
is why consecutive strips looked like the legs barely moved. Sampling **inside one
cycle at 1/8 steps** guarantees the strip covers contact -> passing -> contact.

## Fixes applied per frame

    background   flood fill from the border (the backdrop is nearly flat now,
                 measured only 2 distinct colours, but a fill is still safer
                 than a global threshold at the silhouette edge)
    scale        every frame normalised to the median figure height
    feet         lowest opaque row locked to one baseline
    centre       aligned on the waist band, not the bbox (a lifted boot widens
                 the bbox on one side)

Usage:
    python video_to_walk_period.py --src _walk2.mp4 --start 16 --period 36 \\
        --out walk_strip.png --frames 8
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from video_to_walk import flood_background, bbox, to_rgba   # noqa: E402

FW, FH = 384, 512
BASE_FOOT = FH - 1


def grab(path, idxs):
    import cv2
    cap = cv2.VideoCapture(path)
    out = []
    for i in idxs:
        cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, fr = cap.read()
        if ok:
            out.append((i, cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)))
    cap.release()
    return out


def waist_center(im):
    a = np.asarray(im)
    m = a[:, :, 3] > 40
    h = a.shape[0]
    band = m[int(h * 0.38):int(h * 0.55)]
    cols = np.where(band.any(axis=0))[0]
    if len(cols) == 0:
        cols = np.where(m.any(axis=0))[0]
    return (cols[0] + cols[-1]) / 2.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--start", type=int, default=16)
    ap.add_argument("--period", type=int, default=36)
    ap.add_argument("--frames", type=int, default=8)
    ap.add_argument("--fill", type=float, default=0.94)
    a = ap.parse_args()

    #   sample one cycle: include the start pose and the one just before the
    #   cycle repeats, so the loop is seamless (frame N == frame 0)
    step = a.period / float(a.frames)
    idxs = [int(round(a.start + i * step)) for i in range(a.frames)]
    print("sampling cycle %d..%d, frames %s" % (a.start, a.start + a.period, idxs))

    raw = grab(a.src, idxs)
    items = []
    for i, rgb in raw:
        im = to_rgba(rgb)
        bb = bbox(im)
        if bb is None:
            print("  frame %d: empty" % i)
            continue
        items.append((i, im.crop(bb)))
    print("usable:", [i for i, _ in items])

    heights = [c.height for _, c in items]
    med_h = float(np.median(heights))
    target_h = int(round(FH * a.fill))
    k = target_h / med_h
    print("heights %s  median %.0f  k=%.3f" % (heights, med_h, k))

    cells = []
    for i, c in items:
        w = max(1, int(round(c.width * k)))
        h = max(1, int(round(c.height * k)))
        sm = c.resize((w, h), Image.LANCZOS)
        wc = waist_center(sm)
        x0 = int(round(FW / 2 - wc))
        cell = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        cell.alpha_composite(sm, (x0, FH - h))

        m = np.asarray(cell)[:, :, 3] > 8
        if m.any():
            foot = int(np.where(m.any(axis=1))[0][-1])
            shift = BASE_FOOT - foot
            if shift:
                g = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
                g.alpha_composite(cell, (0, shift))
                cell = g
        cells.append((i, cell))

    n = len(cells)
    out = Image.new("RGBA", (FW * n, FH), (0, 0, 0, 0))
    for j, (_, c) in enumerate(cells):
        out.alpha_composite(c, (j * FW, 0))
    out.save(a.out)
    print("saved", a.out, out.size)

    print("--- verify ---")
    for j, (i, c) in enumerate(cells):
        m = np.asarray(c)[:, :, 3] > 8
        rows = np.where(m.any(axis=1))[0]
        cols = np.where(m.any(axis=0))[0]
        print("  f%d (video %3d) head=%d foot=%d w=%3d" % (
            j, i, rows[0], rows[-1], cols[-1] - cols[0] + 1))
    for j in range(n - 1):
        d = int(np.abs(np.asarray(cells[j][1]).astype(np.int16)
                       - np.asarray(cells[j + 1][1]).astype(np.int16)).sum())
        print("  motion f%d->f%d  %d" % (j, j + 1, d))


if __name__ == "__main__":
    main()
