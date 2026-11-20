# -*- coding: utf-8 -*-
"""Align four independently-generated walk poses into one sprite strip.

## The consistency problem

Generating each pose separately gave correct leg alternation (frame 0 lifts the
dark leg, frame 2 lifts the light leg) but the figures differ in height, robe
length and foot position, because each run re-interprets the character.

## What can be fixed numerically

    scale   normalise every frame so the HEAD-TO-FOOT height is identical
    foot    put every frame's lowest pixel on one baseline
    centre  align by the crotch/hip centre, not the bounding-box centre
            (a lifted boot widens the bbox on one side and would drag the
             body sideways)

## What cannot

Robe length and sleeve shape drift is a generation issue. This script reports
the residual differences so the worst frames can be re-rolled rather than
hidden.

Usage:
    python align_walk_frames.py --out godot/assets/char/walk_right_hd.png
"""
import argparse
import os

import numpy as np
from PIL import Image

APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FW, FH = 384, 512
BASE_FOOT = FH - 1
FILL = 0.92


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


def trim(im, thr=40):
    a = np.asarray(im)
    m = a[:, :, 3] > thr
    if not m.any():
        return im, (0, 0, im.width, im.height)
    rows = np.where(m.any(axis=1))[0]
    cols = np.where(m.any(axis=0))[0]
    bb = (cols[0], rows[0], cols[-1] + 1, rows[-1] + 1)
    return im.crop(bb), bb


def waist_center(im):
    """Horizontal centre of the figure at waist height - the stable landmark.

    Using the bbox centre fails: a lifted boot extends the silhouette on one
    side, so the body appears to slide between frames.
    """
    a = np.asarray(im)
    m = a[:, :, 3] > 40
    h = a.shape[0]
    y0 = int(h * 0.40)
    y1 = int(h * 0.55)
    band = m[y0:y1]
    cols = np.where(band.any(axis=0))[0]
    if len(cols) == 0:
        cols = np.where(m.any(axis=0))[0]
    return (cols[0] + cols[-1]) / 2.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.path.join(APP, "_w{}.png"))
    ap.add_argument("--out", default=os.path.join(
        APP, "godot/assets/char/walk_right_hd.png"))
    a = ap.parse_args()

    cells = []
    refs = []
    for i in range(4):
        p = a.src.format(i)
        im = Image.open(p).convert("RGBA")
        im = despeckle(key_magenta(im), 3)
        im = feather(im, 1)
        cut, bb = trim(im)
        refs.append((im, cut, bb))
        print("frame %d  source %dx%d" % (i, cut.width, cut.height))

    #   ★★★ 统一的是「人物最终高度」，不是缩放系数。
    #     每帧的 bbox 高度不同（931/885/916/881），如果统一用同一个 k，
    #     缩放后高度仍然不同（471/448/463/446），头顶就会差 25px。
    #     正确做法：每帧用自己的 k，把「头顶到脚底」都缩到同一个目标高度。
    target_h = int(round(FH * FILL))
    print("target figure height = %d px" % target_h)

    for i, (im, cut, bb) in enumerate(refs):
        k = target_h / float(cut.height)
        w = max(1, int(round(cut.width * k)))
        h = target_h
        sm = cut.resize((w, h), Image.LANCZOS)

        #   centre on the waist landmark, then foot-lock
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
        print("  frame %d  -> %dx%d  waist_center=%.0f  x0=%d" % (i, w, h, wc, x0))

    out = Image.new("RGBA", (FW * 4, FH), (0, 0, 0, 0))
    for i, c in enumerate(cells):
        out.alpha_composite(c, (i * FW, 0))
    out.save(a.out)
    print("saved", a.out, out.size)

    print("--- verify ---")
    for i, c in enumerate(cells):
        m = np.asarray(c)[:, :, 3] > 8
        rows = np.where(m.any(axis=1))[0]
        cols = np.where(m.any(axis=0))[0]
        print("  f%d head=%d foot=%d w=%d centre=%.0f" % (
            i, rows[0], rows[-1], cols[-1] - cols[0] + 1,
            (cols[0] + cols[-1]) / 2))
    for i in range(3):
        d = int(np.abs(np.asarray(cells[i]).astype(np.int16)
                       - np.asarray(cells[i + 1]).astype(np.int16)).sum())
        print("  motion f%d->f%d  %d" % (i, i + 1, d))


if __name__ == "__main__":
    main()
