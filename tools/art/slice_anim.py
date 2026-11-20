# -*- coding: utf-8 -*-
"""Slice a generated pose row into animation frames and build the sheet.

## Why slicing needs care

`gen_anim.py` returns one wide image with N poses in a row. They are **not**
evenly spaced - the model places them by eye. Slicing at fixed fractions cuts
through arms and leaves the feet at different heights, so the animation jitters.

So slice by **connected components** on the keyed alpha, then:

1. keep the N largest blobs (the figures), ordered left to right;
2. normalise each to a common **foot line** (bottom of its own bbox) and a common
   **head line**, so vertical bob comes from the pose, not from placement;
3. centre each horizontally on its own bbox centre;
4. resize all to one frame so scale never changes mid-cycle.

Usage:
    python slice_anim.py --src walk_raw.png --count 4 --out walk_sheet.png
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ai_sprite_sheet import key_magenta, despeckle, quantize_hard   # noqa: E402


def components(mask):
    """4-connected labelling without scipy: iterative flood fill."""
    h, w = mask.shape
    lab = np.zeros((h, w), np.int32)
    cur = 0
    ys, xs = np.nonzero(mask)
    for y0, x0 in zip(ys, xs):
        if lab[y0, x0]:
            continue
        cur += 1
        stack = [(y0, x0)]
        lab[y0, x0] = cur
        while stack:
            y, x = stack.pop()
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not lab[ny, nx]:
                    lab[ny, nx] = cur
                    stack.append((ny, nx))
    return lab, cur


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--count", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--frame", default="128x160")
    ap.add_argument("--colors", type=int, default=32)
    ap.add_argument("--dirs", type=int, default=4,
                    help="how many direction rows to write (1 = down only)")
    a = ap.parse_args()
    fw, fh = (int(v) for v in a.frame.lower().split("x"))

    img = Image.open(a.src).convert("RGBA")
    img = key_magenta(img)
    img = despeckle(img, 2)
    arr = np.asarray(img)
    mask = arr[:, :, 3] > 40

    lab, n = components(mask)
    if n == 0:
        raise SystemExit("no figure found after keying")
    sizes = [(int((lab == i).sum()), i) for i in range(1, n + 1)]
    sizes.sort(reverse=True)
    keep = [i for _, i in sizes[:a.count]]
    #   order left to right by bbox centre
    boxes = {}
    for i in keep:
        ys, xs = np.nonzero(lab == i)
        boxes[i] = (xs.min(), xs.max(), ys.min(), ys.max())
    keep.sort(key=lambda i: (boxes[i][0] + boxes[i][1]) / 2.0)
    print("components:", n, "kept:", len(keep))

    #   common size: the tallest/widest pose, so nothing is cropped
    maxw = max(boxes[i][1] - boxes[i][0] + 1 for i in keep)
    maxh = max(boxes[i][3] - boxes[i][2] + 1 for i in keep)
    k = min((fh * 0.94) / maxh, (fw * 0.86) / maxw)

    frames = []
    for i in keep:
        x0, x1, y0, y1 = boxes[i]
        sub = np.zeros_like(arr)
        sel = (lab == i)
        sub[sel] = arr[sel]
        cut = Image.fromarray(sub, "RGBA").crop((x0, y0, x1 + 1, y1 + 1))
        w = max(1, int(round(cut.width * k)))
        h = max(1, int(round(cut.height * k)))
        cut = cut.resize((w, h), Image.NEAREST)
        cell = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
        #   feet on the same line, horizontally centred
        cell.alpha_composite(cut, ((fw - w) // 2, fh - 3 - h))
        frames.append(cell)

    frames = [quantize_hard(f, a.colors) for f in frames]
    #   re-quantise together so all frames share ONE palette (no colour flicker)
    strip = Image.new("RGBA", (fw * len(frames), fh), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        strip.alpha_composite(f, (i * fw, 0))
    strip = quantize_hard(strip, a.colors)
    frames = [strip.crop((i * fw, 0, (i + 1) * fw, fh)) for i in range(len(frames))]

    rows = a.dirs if a.dirs > 0 else 1
    sheet = Image.new("RGBA", (fw * len(frames), fh * rows), (0, 0, 0, 0))
    for r in range(rows):
        for c, f in enumerate(frames):
            v = f if r in (0, 2) else f.transpose(Image.FLIP_LEFT_RIGHT)
            sheet.alpha_composite(v, (c * fw, r * fh))
    sheet.save(a.out)
    print("saved", a.out, sheet.size, "frames per row:", len(frames))

    #   report the animation actually differs frame to frame
    diff = []
    for i in range(len(frames) - 1):
        d = np.abs(np.asarray(frames[i], np.int16) - np.asarray(frames[i + 1], np.int16))
        diff.append(float(d.sum()) / 1e6)
    print("frame-to-frame delta:", ["%.2f" % v for v in diff])


if __name__ == "__main__":
    main()
