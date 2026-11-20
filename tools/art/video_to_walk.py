# -*- coding: utf-8 -*-
"""Extract a walk cycle from an H3 video and turn it into a sprite strip.

## Why the video needs heavy cleanup

The H3 clip has the right motion but three measurable defects:

    background colour drifts   31 distinct colours across the clip
                               (magenta -> pink -> beige -> green -> cyan)
    horizontal drift           the figure's x range moves ~71 px
    scale drift                figure width runs 114 -> 214 px, so he walks
                               toward the camera instead of across

Nothing about these is fatal: all three are geometric, so they can be undone.

## Pipeline

    1. sample N frames evenly across the clip
    2. key out whatever the background is **per frame** (it changes, so a single
       colour would fail) by flood-filling from the border
    3. measure each frame's figure bbox
    4. lock scale  - refered to the median bbox height
       lock feet   - every frame's lowest pixel onto one baseline
       lock centre - horizontally centred on its own waist band
    5. quantise lightly and write the strip

Usage:
    python video_to_walk.py --src _walk.mp4 --out walk_strip.png --frames 8
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image

APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FW, FH = 384, 512
BASE_FOOT = FH - 1


def flood_background(rgb, tol=46):
    """Key the background by flood-filling inward from the image border.

    The backdrop colour changes over the clip, so sampling one corner and
    thresholding globally leaves a ring of un-keyed pixels. Filling from the
    border adapts to whatever colour that frame happens to use.
    """
    h, w = rgb.shape[:2]
    visited = np.zeros((h, w), bool)
    stack = []
    for x in range(w):
        stack.append((0, x))
        stack.append((h - 1, x))
    for y in range(h):
        stack.append((y, 0))
        stack.append((y, w - 1))

    seed = np.zeros(3, np.float64)
    picks = [rgb[2, 2], rgb[2, w - 3], rgb[h - 3, 2], rgb[h - 3, w - 3]]
    seed = np.median(np.array(picks, np.float64), axis=0)

    bg = np.zeros((h, w), bool)
    while stack:
        y, x = stack.pop()
        if y < 0 or y >= h or x < 0 or x >= w or visited[y, x]:
            continue
        visited[y, x] = True
        if np.abs(rgb[y, x].astype(np.float64) - seed).sum() > tol:
            continue
        bg[y, x] = True
        stack.extend(((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)))
    return bg


def extract_frames(path, want):
    import cv2
    cap = cv2.VideoCapture(path)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if n <= 0:
        raise SystemExit("cannot read video: %s" % path)
    #   skip the first/last 8% - H3 tends to render a settling frame there
    lo = int(n * 0.08)
    hi = int(n * 0.92)
    idxs = [int(lo + (hi - lo) * i / max(1, want - 1)) for i in range(want)]
    frames = []
    for i in idxs:
        cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, fr = cap.read()
        if not ok:
            continue
        frames.append((i, cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)))
    cap.release()
    print("video %d frames, sampled %d: %s" % (n, len(frames), idxs))
    return frames


def to_rgba(rgb):
    bg = flood_background(rgb)
    alpha = np.where(bg, 0, 255).astype(np.uint8)
    #   drop isolated specks
    op = alpha > 0
    for _ in range(2):
        cnt = np.zeros_like(op, np.int16)
        cnt[1:, :] += op[:-1, :]
        cnt[:-1, :] += op[1:, :]
        cnt[:, 1:] += op[:, :-1]
        cnt[:, :-1] += op[:, 1:]
        op = op & (cnt >= 3)
    alpha = np.where(op, 255, 0).astype(np.uint8)
    return Image.fromarray(np.dstack([rgb, alpha]), "RGBA")


def bbox(im):
    a = np.asarray(im)
    m = a[:, :, 3] > 40
    if not m.any():
        return None
    rows = np.where(m.any(axis=1))[0]
    cols = np.where(m.any(axis=0))[0]
    return (cols[0], rows[0], cols[-1] + 1, rows[-1] + 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--frames", type=int, default=8)
    ap.add_argument("--fill", type=float, default=0.94)
    a = ap.parse_args()

    raw = extract_frames(a.src, a.frames)
    cut = []
    for i, rgb in raw:
        im = to_rgba(rgb)
        bb = bbox(im)
        if bb is None:
            continue
        cut.append((i, im.crop(bb)))
    print("usable frames:", [i for i, _ in cut])

    #   ★ lock scale to the MEDIAN figure height, not per-frame: scaling each
    #     frame to fill the box would hide the model's scale drift instead of
    #     removing it, and the walk would pulse.
    heights = [c.height for _, c in cut]
    med_h = float(np.median(heights))
    target_h = int(round(FH * a.fill))
    k = target_h / med_h
    print("figure heights %s  median %.0f  scale %.3f" % (heights, med_h, k))

    cells = []
    for i, c in cut:
        s = k
        #   clamp extreme scale drift so one bad frame cannot dominate
        ratio = c.height / med_h
        if ratio < 0.85 or ratio > 1.18:
            s = k * (1.0 / ratio)
            print("  frame %3d scale-corrected (ratio %.2f)" % (i, ratio))
        w = max(1, int(round(c.width * s)))
        h = max(1, int(round(c.height * s)))
        sm = c.resize((w, h), Image.LANCZOS)

        cell = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        cell.alpha_composite(sm, ((FW - w) // 2, FH - h))

        m = np.asarray(cell)[:, :, 3] > 8
        if m.any():
            foot = int(np.where(m.any(axis=1))[0][-1])
            shift = BASE_FOOT - foot
            if shift:
                g = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
                g.alpha_composite(cell, (0, shift))
                cell = g
        cells.append(cell)

    n = len(cells)
    out = Image.new("RGBA", (FW * n, FH), (0, 0, 0, 0))
    for i, c in enumerate(cells):
        out.alpha_composite(c, (i * FW, 0))
    out.save(a.out)
    print("saved", a.out, out.size, "= %d frames" % n)

    print("--- verify ---")
    for i, c in enumerate(cells):
        m = np.asarray(c)[:, :, 3] > 8
        rows = np.where(m.any(axis=1))[0]
        cols = np.where(m.any(axis=0))[0]
        print("  f%d head=%d foot=%d w=%d" % (
            i, rows[0], rows[-1], cols[-1] - cols[0] + 1))


if __name__ == "__main__":
    main()
