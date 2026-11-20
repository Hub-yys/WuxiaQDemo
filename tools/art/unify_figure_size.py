# -*- coding: utf-8 -*-
"""Normalise the FIGURE height across direction sheets so all four match.

## The visible problem

In game the front/back sprites render noticeably smaller than the side sprites.
Each sheet was produced from a different H3 clip, and each clip placed the figure
at a different fraction of the frame, so after the shared `160 / frame_height`
scale the actual body ends up at a different on-screen size.

## What to match

Not the frame height - the **head-to-foot span** of the figure. Each sheet is
re-scaled so its span equals one agreed value, then foot-locked so the boots sit
on the same baseline.

Usage:
    python unify_figure_size.py --target 470 \
        godot/assets/char/walk_right_hd.png \
        godot/assets/char/walk_down_hd.png \
        godot/assets/char/walk_up_hd.png
"""
import argparse
import os
import shutil

import numpy as np
from PIL import Image

FW, FH = 384, 512
BASE_FOOT = FH - 1


def frames_of(path, n=8):
    im = Image.open(path).convert("RGBA")
    w = im.width // n
    return [im.crop((i * w, 0, (i + 1) * w, im.height)) for i in range(n)], w


def span(f):
    a = np.asarray(f)
    m = a[:, :, 3] > 8
    if not m.any():
        return None
    rows = np.where(m.any(axis=1))[0]
    return int(rows[0]), int(rows[-1])


def waist_cx(f):
    a = np.asarray(f)
    m = a[:, :, 3] > 40
    h = a.shape[0]
    band = m[int(h * 0.38):int(h * 0.52)]
    cols = np.where(band.any(axis=0))[0]
    if len(cols) == 0:
        cols = np.where(m.any(axis=0))[0]
    return (cols[0] + cols[-1]) / 2.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--target", type=int, default=470)
    ap.add_argument("--frames", type=int, default=8)
    ap.add_argument("--no-backup", action="store_true")
    a = ap.parse_args()

    for path in a.paths:
        frames, fw = frames_of(path, a.frames)
        sp = [span(f) for f in frames]
        sp = [s for s in sp if s]
        if not sp:
            print("%-40s EMPTY" % os.path.basename(path))
            continue
        med = float(np.median([b - t + 1 for t, b in sp]))
        k = a.target / med
        print("%-32s span %3.0f -> %d  (scale %.3f)" % (
            os.path.basename(path), med, a.target, k))

        out = []
        for f in frames:
            w2 = max(1, int(round(f.width * k)))
            h2 = max(1, int(round(f.height * k)))
            sm = f.resize((w2, h2), Image.LANCZOS)
            r = span(sm)
            if r is None:
                out.append(f)
                continue
            t2, b2 = r
            cx = waist_cx(sm)
            cell = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
            cell.alpha_composite(sm, (int(round(FW / 2 - cx)), BASE_FOOT - b2))
            out.append(cell)

        #   最终再锁一次，确保缩放误差不会残留
        final = []
        for f in out:
            r = span(f)
            if r is None:
                final.append(f)
                continue
            t3, b3 = r
            shift = BASE_FOOT - b3
            if shift:
                g = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
                g.alpha_composite(f, (0, shift))
                f = g
            final.append(f)

        strip = Image.new("RGBA", (FW * len(final), FH), (0, 0, 0, 0))
        for i, f in enumerate(final):
            strip.alpha_composite(f, (i * FW, 0))

        if not a.no_backup:
            bak = path + ".bak"
            if not os.path.exists(bak):
                shutil.copyfile(path, bak)
        strip.save(path)

        spans = [span(f) for f in final]
        tops = [t for t, _ in spans if t is not None]
        bots = [b for _, b in spans if b is not None]
        print("   -> spans %s  head %d..%d  foot %d..%d" % (
            [b - t + 1 for t, b in spans if t is not None],
            min(tops), max(tops), min(bots), max(bots)))


if __name__ == "__main__":
    main()
