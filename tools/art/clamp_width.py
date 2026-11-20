# -*- coding: utf-8 -*-
"""Hold the horizontal silhouette to a constant width by cropping the excess.

## The measurement that justifies it

Frame widths across the 8-frame cycle: 187 178 191 194 202 201 198 201
That is 24 px of breathing on the silhouette. A constant horizontal scale does
not fix it (a uniform 0.88 shrink only takes it to 21 px) because the swing is in
the shape, not the size.

## The fix

Pick the MEDIAN width and crop every frame to it, centred on the waist axis.
Whatever sticks out past that budget - which is exactly the swinging robe hem -
gets trimmed. The figure keeps its vertical motion (knees, hem bob) so the walk
is still readable, but the left-right rock is capped by construction.

This does clip a few pixels of hem on the widest frames. At 160 px display height
that is sub-pixel, and it is the price of a steady silhouette.

Usage:
    python clamp_width.py --src _wf4_locked.png --out _wf4_wide.png \
        --frames 8 --pad 2
"""
import argparse

import numpy as np
from PIL import Image

FW, FH = 384, 512


def load(path, n):
    im = Image.open(path).convert("RGBA")
    w = im.width // n
    return [im.crop((i * w, 0, (i + 1) * w, im.height)) for i in range(n)]


def waist_cx(f):
    a = np.asarray(f)
    m = a[:, :, 3] > 8
    h = a.shape[0]
    band = m[int(h * 0.38):int(h * 0.55)]
    cols = np.where(band.any(axis=0))[0]
    if len(cols) == 0:
        cols = np.where(m.any(axis=0))[0]
    return (cols[0] + cols[-1]) / 2.0


def width_of(f):
    a = np.asarray(f)
    m = a[:, :, 3] > 8
    cols = np.where(m.any(axis=0))[0]
    return int(cols[-1] - cols[0] + 1)


def foot_lock(f, baseline=FH - 1):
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--frames", type=int, default=8)
    ap.add_argument("--pad", type=int, default=2,
                    help="extra px allowed beyond the median width")
    a = ap.parse_args()

    frames = load(a.src, a.frames)
    widths = [width_of(f) for f in frames]
    med = int(np.median(widths))
    budget = med + a.pad
    print("widths %s  median %d  budget %d" % (widths, med, budget))

    out = []
    for i, f in enumerate(frames):
        cx = waist_cx(f)
        half = budget / 2.0
        box = (int(round(cx - half)), 0, int(round(cx + half)), f.height)
        #   clamp the crop box inside the frame
        x0 = max(0, box[0])
        x1 = min(f.width, box[2])
        cut = f.crop((x0, 0, x1, f.height))
        cell = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        cell.alpha_composite(cut, (int(round(FW / 2 - cut.width / 2.0)), 0))
        out.append(foot_lock(cell))
        print("  f%d width %3d -> %3d" % (i, widths[i], width_of(out[-1])))

    ws = [width_of(f) for f in out]
    cxs = [waist_cx(f) for f in out]
    print("after  widths %s  travel %d" % (ws, max(ws) - min(ws)))
    print("       centre drift %.0f px" % (max(cxs) - min(cxs)))

    strip = Image.new("RGBA", (FW * len(out), FH), (0, 0, 0, 0))
    for i, f in enumerate(out):
        strip.alpha_composite(f, (i * FW, 0))
    strip.save(a.out)
    print("saved", a.out, strip.size)


if __name__ == "__main__":
    main()
