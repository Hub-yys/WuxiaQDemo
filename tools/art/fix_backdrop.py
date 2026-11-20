# -*- coding: utf-8 -*-
"""Remove background colour drift from an H3 clip.

## What "the picture looks like it's shaking" actually was

The figure is not moving: measured head/shoulder/waist centres are flat to within
3 px. What changes is the **backdrop brightness**:

    frame   0   (83, 86, 97)
    frame  30   (93, 96, 107)
    frame  60   (100, 100, 112)
    frame  90   (107, 109, 116)
    frame 120   (134, 118, 130)   <- drifting toward mauve

There is no spatial gradient (all four corners match), so it is a global exposure
/ white-balance drift over the 5 s clip. A large flat area slowly changing value
is very easy for the eye to read as motion, which is why it feels like the shot
is rocking.

## Fix

For each frame:
    1. sample the backdrop (median of the four corners)
    2. compute a per-channel gain that maps it back to one reference colour
    3. apply that gain to the whole frame

A single per-frame gain keeps the character's own shading intact - it corrects
the exposure drift without touching the pose, the arm swing or the edges.

Usage:
    python fix_backdrop.py --src in.mp4 --out out.mp4
"""
import argparse

import numpy as np

FW_REF = np.array([83.0, 86.0, 97.0])       # the frame-0 backdrop


def corners(fr):
    h, w = fr.shape[0], fr.shape[1]
    s = 6
    return np.array([
        fr[s:h // 8, s:w // 8].reshape(-1, 3).mean(axis=0),
        fr[s:h // 8, w - w // 8:w - s].reshape(-1, 3).mean(axis=0),
        fr[h - h // 8:h - s, s:w // 8].reshape(-1, 3).mean(axis=0),
        fr[h - h // 8:h - s, w - w // 8:w - s].reshape(-1, 3).mean(axis=0),
    ])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    import cv2

    cap = cv2.VideoCapture(a.src)
    fps = cap.get(cv2.CAP_PROP_FPS) or 24
    frames = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        frames.append(fr)                       # BGR
    cap.release()

    bgs = []
    for fr in frames:
        c = corners(fr.astype(np.float32))
        bgs.append(np.median(c, axis=0))
    bgs = np.array(bgs)
    print("backdrop start %s  end %s  drift %.0f" % (
        np.round(bgs[0]).astype(int), np.round(bgs[-1]).astype(int),
        np.abs(bgs[-1] - bgs[0]).max()))

    #   ★ 参考色用第一帧而不是常数：保持片子的原始色调，只抹平漂移
    #   ★★★ 参考色用「全程中位数」而不是第一帧。
    #     实测这条片子的色温在第 8 帧跳变（G 84→89，之后一路漂到 117），
    #     拿第一帧当基准会把前 7 帧判成异常，反而让开头看起来"抖一下"。
    #     用中位数：前后段都被拉到同一个中间值，没有哪一段是异类。
    ref = np.median(bgs, axis=0)

    h, w = frames[0].shape[:2]
    out = cv2.VideoWriter(a.out, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    for fr, bg in zip(frames, bgs):
        #   ★ 逐通道增益只对「灰轴」有效：当漂移带有色偏时（正面末段偏紫红），
        #     单独乘系数仍会留下残差。所以再加一步「灰世界」校正：
        #     把该帧的有效背景拉回到参考色，同时保留其平均亮度关系。
        g = ref / np.maximum(bg, 1.0)
        g = np.clip(g, 0.70, 1.40)
        corrected = fr.astype(np.float32) * g[None, None, :]
        #   残差补偿：重新测一次背景，若仍偏就再补一个很小的增量增益
        c2 = np.median(corners(corrected), axis=0)
        g2 = np.clip(ref / np.maximum(c2, 1.0), 0.85, 1.20)
        corrected = np.clip(corrected * g2[None, None, :], 0, 255)
        out.write(corrected.astype(np.uint8))
    out.release()
    print("saved", a.out)

    #   verify
    cap = cv2.VideoCapture(a.out)
    nb = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        nb.append(np.median(corners(fr.astype(np.float32)), axis=0))
    cap.release()
    nb = np.array(nb)
    print("--- verify ---")
    print("backdrop after: start %s end %s  drift %.1f" % (
        np.round(nb[0]).astype(int), np.round(nb[-1]).astype(int),
        np.abs(nb[-1] - nb[0]).max()))
    print("max channel deviation from ref: %.1f" % np.abs(nb - ref).max())


if __name__ == "__main__":
    main()
