# -*- coding: utf-8 -*-
"""Force a real pixel-art look by making every NxN block one flat colour.

## The measurement that matters

Same-colour horizontal run length (how many pixels in a row share a colour):

    our player    p50 = 1   p90 = 2     <- nearly every pixel differs from its
                                           neighbour, which the eye reads as
                                           noise / "high-res mush"
    npc_ahe       p50 = 5   p90 = 8     <- hand-placed 5px clusters

Colour COUNT is not the issue (40 vs 227). What makes hand-drawn pixel art look
like pixel art is that **each colour occupies a solid block**, not a scatter of
single pixels.

## Fix

Pick one colour per NxN block and paint the whole block with it. With N=2 a
128x160 sprite becomes effectively 64x80 of real information, which is the
density of classic JRPG characters - and the run length jumps to ~2-3 directly.

Also re-snap the silhouette: after block averaging the alpha edges get ragged,
so any block that is more than half opaque becomes fully opaque and the rest
becomes transparent. That gives a clean stepped outline.

Usage:
    python pixelize.py --src in.png --out out.png --cell 2
"""
import argparse
import os

import numpy as np
from PIL import Image


def blockify(img, cell=2, alpha_thr=0.5):
    """Average each cell x cell block to one colour; snap alpha to 0/255."""
    a = np.asarray(img.convert("RGBA")).astype(np.float64)
    h, w = a.shape[0], a.shape[1]
    out = np.zeros_like(a)

    for by in range(0, h, cell):
        for bx in range(0, w, cell):
            blk = a[by:by + cell, bx:bx + cell]
            alpha = blk[:, :, 3]
            cover = (alpha > 40).mean()
            if cover < alpha_thr:
                out[by:by + cell, bx:bx + cell] = [0, 0, 0, 0]
                continue
            m = alpha > 40
            if not m.any():
                out[by:by + cell, bx:bx + cell] = [0, 0, 0, 0]
                continue
            rgb = np.median(blk[m][:, :3], axis=0)
            out[by:by + cell, bx:bx + cell, :3] = rgb
            out[by:by + cell, bx:bx + cell, 3] = 255
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")


def reduce_colors(img, n=24):
    """Hard palette reduction, no dithering (dithering re-introduces noise)."""
    arr = np.asarray(img)
    q = img.convert("RGB").quantize(colors=n, method=Image.MEDIANCUT,
                                    dither=Image.Dither.NONE)
    pal = np.array(q.getpalette()[:n * 3], np.int32).reshape(-1, 3)
    ids = np.asarray(q).astype(np.int32)
    out = arr.copy()
    out[:, :, :3] = pal[ids]
    return Image.fromarray(out, "RGBA")


def runs(img):
    a = np.asarray(img)
    m = a[:, :, 3] > 8
    vals = []
    for y in range(a.shape[0]):
        x = 0
        while x < a.shape[1]:
            if not m[y, x]:
                x += 1
                continue
            c = a[y, x, :3]
            n = 0
            while x < a.shape[1] and m[y, x] and (a[y, x, :3] == c).all():
                n += 1
                x += 1
            vals.append(n)
    return vals


def process(src, dst, cell=2, colors=24):
    im = Image.open(src).convert("RGBA")
    before = runs(im)
    im = blockify(im, cell)
    im = reduce_colors(im, colors)
    after = runs(im)
    im.save(dst)
    a = np.asarray(im)
    m = a[:, :, 3] > 8
    print("saved", dst, im.size)
    print("  run p50  %2.0f -> %2.0f    p90 %2.0f -> %2.0f" % (
        np.percentile(before, 50), np.percentile(after, 50),
        np.percentile(before, 90), np.percentile(after, 90)))
    print("  colours %d    opaque px %d" % (
        len(np.unique(a[m][:, :3], axis=0)), m.sum()))
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cell", type=int, default=2)
    ap.add_argument("--colors", type=int, default=24)
    a = ap.parse_args()
    process(a.src, a.out, a.cell, a.colors)


if __name__ == "__main__":
    main()
