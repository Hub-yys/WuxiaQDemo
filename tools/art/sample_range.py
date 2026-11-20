# -*- coding: utf-8 -*-
"""Sample only the compositionally-stable head of an H3 clip.

## Why a frame range is needed

H3 ignores "keep the character the same size" for the walk-away shot: measured
figure height falls 449 -> 315 px across the clip, so the figure recedes. The
first ~24 frames are flat (449, 449, 449, 448, 447, 444), which is about one
second - enough for a full stride at 24 fps.

So the strip is built from frames 0..24 instead of the whole clip.

Usage:
    python sample_range.py --src _walk_back2.mp4 --start 0 --end 24 \
        --out _walk_back_stable.png --frames 8
"""
import argparse
import os
import sys

import cv2
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from video_to_walk import to_rgba, bbox     # noqa: E402

FW, FH = 384, 512
BASE_FOOT = FH - 1


def grab(path, idxs):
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
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=24)
    ap.add_argument("--frames", type=int, default=8)
    ap.add_argument("--fill", type=float, default=0.94)
    a = ap.parse_args()

    span = a.end - a.start
    idxs = [int(round(a.start + i * span / max(1, a.frames - 1)))
            for i in range(a.frames)]
    print("sampling frames %s from %s" % (idxs, os.path.basename(a.src)))

    raw = grab(a.src, idxs)
    items = []
    for i, rgb in raw:
        im = to_rgba(rgb)
        bb = bbox(im)
        if bb is None:
            print("  frame %d empty" % i)
            continue
        print("  frame %3d  %dx%d" % (i, bb[2] - bb[0], bb[3] - bb[1]))
        items.append((i, im.crop(bb)))

    hs = [c.height for _, c in items]
    med = float(np.median(hs))
    k = (FH * a.fill) / med
    print("heights %s  median %.0f  k=%.3f" % (hs, med, k))

    cells = []
    for i, c in items:
        w = max(1, int(round(c.width * k)))
        h = int(round(c.height * k))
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
        cells.append(cell)

    out = Image.new("RGBA", (FW * len(cells), FH), (0, 0, 0, 0))
    for j, c in enumerate(cells):
        out.alpha_composite(c, (j * FW, 0))
    out.save(a.out)
    print("saved", a.out, out.size)

    for j, c in enumerate(cells):
        m = np.asarray(c)[:, :, 3] > 8
        r = np.where(m.any(axis=1))[0]
        cols = np.where(m.any(axis=0))[0]
        print("  f%d head=%d foot=%d w=%d" % (j, r[0], r[-1],
                                              cols[-1] - cols[0] + 1))


if __name__ == "__main__":
    main()
