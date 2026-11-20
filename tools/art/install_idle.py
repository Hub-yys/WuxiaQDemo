# -*- coding: utf-8 -*-
"""Install the FRONT-ONLY idle animation into the 4-direction sheet.

Requirement: **idle animation exists only for the front (down) row.** The other
three directions stay as the still frames from the turnaround sheet.

Sheet layout the engine expects (`player.gd`):
    0=down 1=left 2=right 3=up, 4 columns for walk/idle, 6 for run

So:
    down  row  <- the 4 generated idle frames (real breathing)
    left  row  <- still frame, repeated 4x
    right row  <- still frame, repeated 4x
    up    row  <- still frame, repeated 4x

Why not animate every row: the user asked for the front view only, and a side
idle generated separately would drift in style from the turnaround.

Usage:
    python install_idle.py --idle _idle_front.png
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image

FW, FH = 128, 160
BASE_FOOT = 158
APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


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


def despeckle(im, passes=2):
    a = np.asarray(im).copy()
    r = a[:, :, 0].astype(np.int16)
    g = a[:, :, 1].astype(np.int16)
    b = a[:, :, 2].astype(np.int16)
    mag = (r > 120) & (g < 100) & (b > 80) & (r - g > 60) & (b - g > 20)
    for _ in range(passes):
        op = a[:, :, 3] > 40
        edge = np.zeros_like(op)
        edge[1:, :] |= ~op[:-1, :]
        edge[:-1, :] |= ~op[1:, :]
        edge[:, 1:] |= ~op[:, :-1]
        edge[:, :-1] |= ~op[:, 1:]
        kill = mag & op & edge
        a[kill, 3] = 0
        mag &= ~kill
    return Image.fromarray(a, "RGBA")


def split_row(im, expect=4, min_gap=12):
    a = np.asarray(im)
    body = a[:, :, 3] > 40
    colsum = body.sum(axis=0)
    runs = []
    x = 0
    w = a.shape[1]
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
    return runs, body


def foot_lock(f, baseline=BASE_FOOT):
    m = np.asarray(f)[:, :, 3] > 8
    if not m.any():
        return f
    foot = int(np.where(m.any(axis=1))[0][-1])
    shift = baseline - foot
    if shift == 0:
        return f
    g = Image.new("RGBA", f.size, (0, 0, 0, 0))
    g.alpha_composite(f, (0, shift))
    return g


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--idle", default=os.path.join(APP, "_idle_front.png"))
    ap.add_argument("--base", default=os.path.join(APP, "godot/assets/char/player_shenqingya.png"))
    ap.add_argument("--out-dir", default=os.path.join(APP, "godot/assets/char"))
    ap.add_argument("--colors", type=int, default=40)
    a = ap.parse_args()

    #   ---- base sheet: the turnaround rows (still frames) ----
    base = Image.open(a.base).convert("RGBA")
    stills = {}
    for r, n in enumerate(("front", "left", "right", "back")):
        stills[n] = base.crop((0, r * FH, FW, (r + 1) * FH))

    #   ---- idle row: 4 generated front frames ----
    src = Image.open(a.idle).convert("RGBA")
    src = despeckle(key_magenta(src))
    runs, body = split_row(src, 4)
    print("idle frames:", runs)
    if len(runs) != 4:
        raise SystemExit("expected 4 idle frames, got %d" % len(runs))

    boxes = []
    for x0, x1 in runs:
        sub = body[:, x0:x1 + 1]
        rows = np.where(sub.any(axis=1))[0]
        cols = np.where(sub.any(axis=0))[0]
        boxes.append((x0 + cols[0], rows[0], x0 + cols[-1] + 1, rows[-1] + 1))

    maxh = max(b[3] - b[1] for b in boxes)
    k = (FH * 0.94) / float(maxh)
    print("unified scale k=%.3f" % k)

    #   ★★★ 每帧的 bbox 宽度不同（55/72/74/69），分别居中会让角色左右跳。
    #     必须以**同一参考宽度**缩放：取四帧 bbox 宽度的中位数，
    #     所有帧按「自己的宽度 vs 参考宽度」再等比缩一次，
    #     这样人物的实际占宽在四帧里保持一致。
    import statistics
    raw_w = [b[2] - b[0] for b in boxes]
    raw_h = [b[3] - b[1] for b in boxes]
    ref_w = statistics.median(raw_w)
    ref_h = max(raw_h)
    k = (FH * 0.94) / float(ref_h)
    print("raw widths %s  median %.0f  -> ref frame width %.0f px"
          % (raw_w, ref_w, ref_w * k))

    idle_frames = []
    for i, bb in enumerate(boxes):
        cut = src.crop(bb)
        #   先统一到参考宽高，再按 k 缩放；用 LANCZOS 保证边缘平滑
        cut = cut.resize((int(round(ref_w)), int(round(ref_h))), Image.LANCZOS)
        w = max(1, int(round(cut.width * k)))
        h = max(1, int(round(cut.height * k)))
        sm = cut.resize((w, h), Image.LANCZOS)
        cell = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        cell.alpha_composite(sm, ((FW - w) // 2, 0))
        idle_frames.append(foot_lock(cell))
        print("  idle f%d %dx%d -> %dx%d" % (i, cut.width, cut.height, w, h))

    #   ---- assemble: only the down row animates ----
    rows = [
        idle_frames,
        [stills["front"] and stills["left"]] * 4,
        [stills["right"]] * 4,
        [stills["back"]] * 4,
    ]

    #   one palette across everything
    strip = Image.new("RGBA", (FW * 4, FH * 4), (0, 0, 0, 0))
    for r, frames in enumerate(rows):
        for c, f in enumerate(frames):
            strip.alpha_composite(f, (c * FW, r * FH))
    q = strip.convert("RGB").quantize(colors=a.colors, method=Image.MEDIANCUT,
                                      dither=Image.Dither.NONE)
    pal = np.array(q.getpalette()[:a.colors * 3], np.int32).reshape(-1, 3)
    ids = np.asarray(q).astype(np.int32)
    arr = np.asarray(strip).copy()
    arr[:, :, :3] = pal[ids]
    strip = Image.fromarray(arr, "RGBA")

    out = Image.new("RGBA", (FW * 4, FH * 4), (0, 0, 0, 0))
    for r in range(4):
        for c in range(4):
            out.alpha_composite(strip.crop((c * FW, r * FH, (c + 1) * FW, (r + 1) * FH)),
                                (c * FW, r * FH))
    p = os.path.join(a.out_dir, "player_shenqingya_idle.png")
    out.save(p)
    print("saved", p, out.size)

    #   the walk sheet keeps the turnaround stills for all four directions
    base.save(os.path.join(a.out_dir, "player_shenqingya.png"))
    print("walk sheet kept as turnaround")

    #   ---- verify: only row 0 differs frame to frame ----
    print("--- per-row frame motion ---")
    for r, n in enumerate(("down", "left", "right", "up")):
        ds = []
        for c in range(3):
            x = np.asarray(out.crop((c * FW, r * FH, (c + 1) * FW, (r + 1) * FH)), np.int16)
            y = np.asarray(out.crop(((c + 1) * FW, r * FH, (c + 2) * FW, (r + 1) * FH)), np.int16)
            ds.append(round(float(np.abs(x - y).sum()) / 1e3, 1))
        print("  %-6s %s %s" % (n, ds, "<- animated" if r == 0 else "(static, expected)"))


if __name__ == "__main__":
    main()
