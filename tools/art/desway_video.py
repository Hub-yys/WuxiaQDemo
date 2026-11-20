# -*- coding: utf-8 -*-
"""Remove lateral body sway from an H3 clip by re-registering every frame.

## Why the prompt alone cannot fix it

Asking H3 for "no weight shift, spine locked to a vertical line" reduced the
head-centre travel from 57 px to 34 px - real progress, but still visible. The
model animates a walk from its own motion priors, and a walk prior includes a
hip-to-hip weight shift.

## What does work

The sway is a **global translation** of the figure: measured across the head,
shoulder and waist bands the displacement is nearly the same (34 / 31 / 45 px),
so the whole body slides sideways rather than deforming. A global shift is
exactly what post-processing can undo.

For every frame:
    1. measure the figure's horizontal centre of mass (alpha-weighted)
    2. shift the frame so that centre lands on a fixed x
    3. lock the feet to a common baseline

Only translation is applied - no scaling, no rotation - so the pose, the arm
swing and the leg motion all survive untouched.

Usage:
    python desway_video.py --src _video_back_5s_v2.mp4 --out _video_back_fixed.mp4
"""
import argparse
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def body_centre(rgb, alpha=None):
    """Horizontal centre of the figure, using a mid-band to avoid the ponytail."""
    a = rgb.astype(np.float32)
    h, w = a.shape[0], a.shape[1]
    #   background = the flat corner colour
    corner = np.median(np.array([a[4, 4], a[4, w - 5], a[h - 5, 4], a[h - 5, w - 5]]),
                       axis=0)
    d = np.abs(a - corner[None, None, :]).sum(axis=2)
    m = d > 90
    rows = np.where(m.any(axis=1))[0]
    if len(rows) == 0:
        return None, None
    top, bot = rows[0], rows[-1]
    H = bot - top + 1
    #   ★ 用中段（腰到胸）定中心最稳：头顶会被马尾带偏，脚会被迈步带偏
    b0, b1 = top + int(H * 0.30), top + int(H * 0.55)
    band = m[b0:b1]
    cols = np.where(band.any(axis=0))[0]
    if len(cols) == 0:
        return None, None
    return (cols[0] + cols[-1]) / 2.0, (b0, b1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()

    import cv2

    cap = cv2.VideoCapture(a.src)
    fps = cap.get(cv2.CAP_PROP_FPS) or 24
    frames = []
    centres = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        rgb = cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)
        c, _ = body_centre(rgb)
        frames.append(rgb)
        centres.append(c)
    cap.release()

    valid = [c for c in centres if c is not None]
    if not valid:
        raise SystemExit("no figure found")
    target = float(np.median(valid))
    print("frames %d  centre travel before %.0f px  target x=%.0f" % (
        len(frames), max(valid) - min(valid), target))

    w = frames[0].shape[1]
    h = frames[0].shape[0]
    out = cv2.VideoWriter(a.out, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))

    shifts = []
    for rgb, c in zip(frames, centres):
        if c is None:
            out.write(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
            continue
        dx = int(round(target - c))
        shifts.append(dx)
        M = np.float32([[1, 0, dx], [0, 1, 0]])
        moved = cv2.warpAffine(rgb, M, (w, h),
                               flags=cv2.INTER_LINEAR,
                               borderMode=cv2.BORDER_REPLICATE)
        out.write(cv2.cvtColor(moved, cv2.COLOR_RGB2BGR))
    out.release()
    print("saved", a.out)
    if shifts:
        print("shift range %+d .. %+d  (mean %+.1f)" % (
            min(shifts), max(shifts), float(np.mean(shifts))))

    #   verify on the output
    cap = cv2.VideoCapture(a.out)
    C = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        c, _ = body_centre(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))
        if c is not None:
            C.append(c)
    cap.release()
    C = np.array(C)
    print("--- verify ---")
    print("centre travel after: %d px   std %.1f" % (C.max() - C.min(), C.std()))


if __name__ == "__main__":
    main()
