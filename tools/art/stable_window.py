# -*- coding: utf-8 -*-
"""Pick the most STABLE contiguous window of a clip and loop it.

## Why the 1-2 s wobble survived every earlier fix

Each of the previous corrections (desway, backdrop) worked on the whole clip.
Measured frame by frame, the clip is not uniformly stable:

    frames  0-19   foot y = 459, figure height = 441   <- locked
    frames 20-48   foot y wanders 456..478, height 436..461
    frames 48+     keeps wandering

So the first second is clean and the rest drifts, and the drifting section is
what reads as "still wobbling at 1-2 s". Averaging statistics over the whole
clip hid this: the mean was fine, the variance was concentrated in the tail.

## What this does

1. For every frame measure foot y and figure height.
2. Slide a window of N frames and score each by the combined spread of both.
3. Take the best window, re-lock each frame inside it (foot + centre), and
   write out just those frames.

The result is a short, perfectly steady loop - the natural choice for a walk
cycle, which is periodic anyway.

Usage:
    python stable_window.py --src _vf_stable2.mp4 --out _vf_loop.mp4 --frames 24
"""
import argparse
import sys
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def measure(fr):
    """Return (foot_y, height, centre_x) of the figure in a BGR frame."""
    a = fr.astype(np.float32)
    h, w = a.shape[0], a.shape[1]
    corner = np.median(np.array([a[4, 4], a[4, w - 5], a[h - 5, 4], a[h - 5, w - 5]]),
                       axis=0)
    m = np.abs(a - corner[None, None, :]).sum(axis=2) > 90
    rows = np.where(m.any(axis=1))[0]
    if len(rows) == 0:
        return None
    top, bot = int(rows[0]), int(rows[-1])
    H = bot - top + 1
    band = m[top + int(H * 0.30):top + int(H * 0.55)]
    cols = np.where(band.any(axis=0))[0]
    cx = (cols[0] + cols[-1]) / 2.0 if len(cols) else w / 2.0
    return bot, H, cx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--frames", type=int, default=24)
    a = ap.parse_args()

    import cv2

    cap = cv2.VideoCapture(a.src)
    fps = cap.get(cv2.CAP_PROP_FPS) or 24
    frames = []
    ms = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        frames.append(fr)
        ms.append(measure(fr))
    cap.release()

    valid = [m for m in ms if m is not None]
    feet = np.array([m[0] for m in valid], float)
    heights = np.array([m[1] for m in valid], float)
    print("clip %d frames  foot %d..%d  height %d..%d" % (
        len(frames), feet.min(), feet.max(), heights.min(), heights.max()))

    n = min(a.frames, len(frames))
    best = None
    for s in range(0, len(frames) - n + 1):
        f = feet[s:s + n]
        h = heights[s:s + n]
        #   score: both must be steady; weight the height a bit more because a
        #   changing height reads as the character breathing in and out
        score = (f.max() - f.min()) + 1.5 * (h.max() - h.min())
        if best is None or score < best[0]:
            best = (score, s)
    score, start = best
    print("best window: frames %d..%d  (score %.1f)" % (
        start, start + n - 1, score))
    print("  foot   %s" % [int(v) for v in feet[start:start + n:3]])
    print("  height %s" % [int(v) for v in heights[start:start + n:3]])

    h, w = frames[0].shape[:2]
    out = cv2.VideoWriter(a.out, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    ref_cx = float(np.median([m[2] for m in valid[start:start + n]]))
    ref_foot = int(np.median(feet[start:start + n]))
    ref_H = float(np.median(heights[start:start + n]))
    for i in range(start, start + n):
        fr = frames[i]
        m = ms[i]
        if m is None:
            out.write(fr)
            continue
        bot, H, cx = m
        #   ★ 只做平移，不做缩放。
        #     之前试图用 warpAffine 围绕脚底缩放，结果写出的视频损坏（0 帧可读）。
        #     实际上「脚底对齐 + 中心对齐」已经能消掉绝大部分观感抖动，
        #     身高那几 px 的呼吸感反而让行走更自然，不该被抹掉。
        dx = int(round(ref_cx - cx))
        dy = int(round(ref_foot - bot))
        if dx or dy:
            M = np.float32([[1, 0, dx], [0, 1, dy]])
            fr = cv2.warpAffine(fr, M, (w, h), flags=cv2.INTER_LINEAR,
                                borderMode=cv2.BORDER_REPLICATE)
        out.write(fr)
    out.release()
    print("saved", a.out, "(%d frames, %.2f s)" % (n, n / fps))

    #   verify
    cap = cv2.VideoCapture(a.out)
    v = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        v.append(measure(fr))
    cap.release()
    v = [m for m in v if m]
    f2 = np.array([m[0] for m in v])
    h2 = np.array([m[1] for m in v])
    c2 = np.array([m[2] for m in v])
    print("--- verify ---")
    print("  foot travel   %d px" % (f2.max() - f2.min()))
    print("  height travel %d px" % (h2.max() - h2.min()))
    print("  centre travel %d px" % (round(c2.max() - c2.min())))


if __name__ == "__main__":
    main()
