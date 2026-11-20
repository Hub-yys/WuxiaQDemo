# -*- coding: utf-8 -*-
"""Cut an HD walk row into frames, foot-locked and width-normalised.

## Why both locks are needed

* **Foot lock** - the four generated poses have their boots at different
  heights (a lifted leg makes the silhouette bottom rise). Without locking to one
  baseline the character bobs up and down instead of walking.
* **Width lock** - the bounding boxes differ by tens of pixels, so centring each
  one separately makes the body slide left/right between frames. All frames are
  re-scaled to a common reference width and height before centring.

Both are applied in *frame space*, after scaling to the target frame, so the
numbers reported are the ones the engine will actually use.

Usage:
    python slice_walk_hd.py --src _walk_right_hd.png --out walk_right_hd.png
"""
import argparse
import os

import numpy as np
from PIL import Image

APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FW, FH = 384, 512
BASE_FOOT = FH - 1


def key_magenta(im, tol=110):
    a = np.asarray(im.convert("RGB")).astype(np.int16)
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    h, w = a.shape[0], a.shape[1]
    corners = np.array([a[2, 2], a[2, w - 3], a[h - 3, 2], a[h - 3, w - 3]])
    bgc = np.median(corners, axis=0)
    bg = np.abs(a - bgc[None, None, :]).sum(axis=2) < tol
    bg |= (r > 170) & (g < 90) & (b > 110)
    return Image.fromarray(
        np.dstack([a.astype(np.uint8), np.where(bg, 0, 255).astype(np.uint8)]),
        "RGBA")


def despeckle(im, passes=3):
    """Remove magenta fringing that survives the chroma key."""
    a = np.asarray(im).copy()
    for _ in range(passes):
        r = a[:, :, 0].astype(np.int16)
        g = a[:, :, 1].astype(np.int16)
        b = a[:, :, 2].astype(np.int16)
        mag = (r > 110) & (g < 105) & (b > 80) & (r - g > 45) & (b - g > 15)
        op = a[:, :, 3] > 40
        edge = np.zeros_like(op)
        edge[1:, :] |= ~op[:-1, :]
        edge[:-1, :] |= ~op[1:, :]
        edge[:, 1:] |= ~op[:, :-1]
        edge[:, :-1] |= ~op[:, 1:]
        kill = mag & op & edge
        if not kill.any():
            break
        a[kill, 3] = 0
    return Image.fromarray(a, "RGBA")


def feather(im, rounds=1):
    a = np.asarray(im).copy()
    alpha = a[:, :, 3]
    for _ in range(rounds):
        op = alpha > 128
        edge = np.zeros_like(op)
        edge[1:, :] |= ~op[:-1, :]
        edge[:-1, :] |= ~op[1:, :]
        edge[:, 1:] |= ~op[:, :-1]
        edge[:, :-1] |= ~op[:, 1:]
        alpha[edge & op] = 180
    a[:, :, 3] = alpha
    return Image.fromarray(a, "RGBA")


def split_row(im, expect=4, min_gap=15):
    a = np.asarray(im)
    body = a[:, :, 3] > 40
    colsum = body.sum(axis=0)
    runs = []
    x = 0
    w = im.width
    while x < w:
        if colsum[x] < 4:
            x += 1
            continue
        x0 = x
        gap = 0
        while x < w:
            if colsum[x] < 4:
                gap += 1
                if gap >= min_gap:
                    break
            else:
                gap = 0
            x += 1
        runs.append((x0, x - gap))
    runs.sort(key=lambda t: t[1] - t[0], reverse=True)
    runs = sorted(runs[:expect], key=lambda t: t[0])
    boxes = []
    for x0, x1 in runs:
        sub = body[:, x0:x1 + 1]
        rows = np.where(sub.any(axis=1))[0]
        cols = np.where(sub.any(axis=0))[0]
        boxes.append((x0 + cols[0], rows[0], x0 + cols[-1] + 1, rows[-1] + 1))
    return boxes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.path.join(APP, "_walk_right_hd.png"))
    ap.add_argument("--out", default=os.path.join(
        APP, "godot/assets/char/walk_right_hd.png"))
    ap.add_argument("--fill", type=float, default=0.94)
    a = ap.parse_args()

    im = Image.open(a.src).convert("RGBA")
    im = despeckle(key_magenta(im), 3)
    im = feather(im, 1)
    boxes = split_row(im)
    print("frames:", len(boxes))
    if len(boxes) != 4:
        raise SystemExit("expected 4 frames, got %d" % len(boxes))
    for i, b in enumerate(boxes):
        print("  f%d %dx%d" % (i, b[2] - b[0], b[3] - b[1]))

    #   ★ width lock: every frame scaled to the SAME reference size
    ref_w = max(b[2] - b[0] for b in boxes)
    ref_h = max(b[3] - b[1] for b in boxes)
    k = (FH * a.fill) / float(ref_h)
    tw = int(round(ref_w * k))
    th = int(round(ref_h * k))
    if tw > FW * 0.98:
        k *= (FW * 0.98) / tw
        tw = int(round(ref_w * k))
        th = int(round(ref_h * k))
    print("reference %dx%d  -> frame %dx%d (k=%.3f)" % (ref_w, ref_h, tw, th, k))

    frames = []
    for i, bb in enumerate(boxes):
        cut = im.crop(bb)
        #   normalise the crop to the reference size first, then scale
        cut = cut.resize((ref_w, ref_h), Image.LANCZOS)
        cut = cut.resize((tw, th), Image.LANCZOS)
        cell = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        cell.alpha_composite(cut, ((FW - tw) // 2, FH - th))

        #   ★ foot lock: measure this frame's lowest pixel, shift to the baseline
        m = np.asarray(cell)[:, :, 3] > 8
        if m.any():
            foot = int(np.where(m.any(axis=1))[0][-1])
            shift = BASE_FOOT - foot
            if shift:
                g = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
                g.alpha_composite(cell, (0, shift))
                cell = g
        frames.append(cell)

    out = Image.new("RGBA", (FW * 4, FH), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        out.alpha_composite(f, (i * FW, 0))
    out.save(a.out)
    print("saved", a.out, out.size)

    #   verify
    print("--- verify ---")
    for i, f in enumerate(frames):
        m = np.asarray(f)[:, :, 3] > 8
        rows = np.where(m.any(axis=1))[0]
        cols = np.where(m.any(axis=0))[0]
        print("  f%d head=%d foot=%d  w=%d" % (
            i, rows[0], rows[-1], cols[-1] - cols[0] + 1))
    for i in range(3):
        d = np.abs(np.asarray(frames[i]).astype(np.int16)
                   - np.asarray(frames[i + 1]).astype(np.int16)).sum()
        print("  motion f%d->f%d  %d" % (i, i + 1, int(d)))


if __name__ == "__main__":
    main()
