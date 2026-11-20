# -*- coding: utf-8 -*-
"""Cut the four-view turnaround into the engine's 4-direction sprite sheet.

Source: `_turnaround.png`, one row of four figures:
    1 FRONT   2 BACK   3 LEFT PROFILE   4 RIGHT PROFILE

Every figure is an independent view, so nothing is mirrored. That is the whole
point of generating a turnaround instead of reusing one drawing.

Key detail: the figures have **different widths** (measured 323 / 340 / 213 /
215 px) because a profile is narrower than a front view. Scaling each to the same
frame width would make the profile look fat, so each is scaled by the SAME
factor - derived from the tallest figure - and then centred.

Engine row order:  0=down(front)  1=left  2=right  3=up(back)

Usage:
    python turnaround_to_sheet.py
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
    """Key the chroma background using the measured corner colour."""
    a = np.asarray(im.convert("RGB")).astype(np.int16)
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    h, w = a.shape[0], a.shape[1]
    corners = np.array([a[2, 2], a[2, w - 3], a[h - 3, 2], a[h - 3, w - 3]])
    bgc = np.median(corners, axis=0)
    d = np.abs(a - bgc[None, None, :]).sum(axis=2)
    bg = d < tol
    bg |= (r > 170) & (g < 90) & (b > 110)
    alpha = np.where(bg, 0, 255).astype(np.uint8)
    return Image.fromarray(np.dstack([a.astype(np.uint8), alpha]), "RGBA")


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


def split_figures(im, min_gap=8):
    """Split the keyed row into four figures by column projection."""
    a = np.asarray(im)
    body = a[:, :, 3] > 40
    colsum = body.sum(axis=0)
    runs = []
    x = 0
    w = a.shape[1]
    thr = 3
    while x < w:
        if colsum[x] < thr:
            x += 1
            continue
        x0 = x
        gap = 0
        while x < w:
            if colsum[x] < thr:
                gap += 1
                if gap >= min_gap:
                    break
            else:
                gap = 0
            x += 1
        runs.append((x0, x - gap))
    #   keep the four widest
    runs.sort(key=lambda t: t[1] - t[0], reverse=True)
    runs = sorted(runs[:4], key=lambda t: t[0])
    return runs, body


def bbox_of(body, x0, x1):
    sub = body[:, x0:x1 + 1]
    rows = np.where(sub.any(axis=1))[0]
    cols = np.where(sub.any(axis=0))[0]
    if len(rows) == 0:
        return None
    return (x0 + cols[0], rows[0], x0 + cols[-1] + 1, rows[-1] + 1)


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
    ap.add_argument("--src", default=os.path.join(APP, "_turnaround.png"))
    ap.add_argument("--out-dir", default=os.path.join(APP, "godot/assets/char"))
    ap.add_argument("--colors", type=int, default=40)
    ap.add_argument("--fill", type=float, default=0.92)
    a = ap.parse_args()

    im = Image.open(a.src).convert("RGBA")
    im = key_magenta(im)
    im = despeckle(im)
    runs, body = split_figures(im)
    print("figures:", runs)

    boxes = []
    for x0, x1 in runs:
        bb = bbox_of(body, x0, x1)
        boxes.append(bb)
        print("  bbox", bb, "w=%d h=%d" % (bb[2] - bb[0], bb[3] - bb[1]))

    #   ★ ONE scale for all four: derived from the tallest figure, so the profile
    #     stays narrower than the front view instead of being stretched wide.
    maxh = max(b[3] - b[1] for b in boxes)
    k = (FH * 0.94) / float(maxh)
    print("unified scale k=%.3f (tallest %d px)" % (k, maxh))

    frames = {}
    for idx, (name, bb) in enumerate(zip(("front", "back", "left", "right"), boxes)):
        cut = im.crop(bb)
        w = max(1, int(round(cut.width * k)))
        h = max(1, int(round(cut.height * k)))
        sm = cut.resize((w, h), Image.LANCZOS)
        cell = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        cell.alpha_composite(sm, ((FW - w) // 2, 0))
        cell = foot_lock(cell)
        frames[name] = cell
        print("  %-6s %dx%d -> %dx%d" % (name, cut.width, cut.height, w, h))

    rows = [frames["front"], frames["left"], frames["right"], frames["back"]]

    #   one palette across all four
    strip = Image.new("RGBA", (FW, FH * 4), (0, 0, 0, 0))
    for r, f in enumerate(rows):
        strip.alpha_composite(f, (0, r * FH))
    q = strip.convert("RGB").quantize(colors=a.colors, method=Image.MEDIANCUT,
                                      dither=Image.Dither.NONE)
    pal = np.array(q.getpalette()[:a.colors * 3], np.int32).reshape(-1, 3)
    ids = np.asarray(q).astype(np.int32)
    arr = np.asarray(strip).copy()
    arr[:, :, :3] = pal[ids]
    strip = Image.fromarray(arr, "RGBA")
    rows = [strip.crop((0, r * FH, FW, (r + 1) * FH)) for r in range(4)]

    #   ★★ 待机呼吸：**只让上半身起伏，脚必须钉在地面上**。
    #     最初我把整帧上下移，结果脚底也跟着动（157~159），
    #     看起来像在「踮脚 / 悬空」。正确做法是切成上下两段：
    #       upper 整体下移 dy，lower（髋以下）保持不动，
    #     再在切分处做 2 行重叠，接缝藏进衣服里。
    sheet = Image.new("RGBA", (FW * 4, FH * 4), (0, 0, 0, 0))
    offsets = (0, 1, 0, -1)
    HIP_Y = int(round(FH * 0.60))
    OV = 2

    def breathe(f, dy):
        """Shift only the upper body; the feet stay planted."""
        if dy == 0:
            return f
        a = np.asarray(f)
        upper = a.copy()
        upper[HIP_Y + OV:, :] = 0
        lower = np.zeros_like(a)
        lower[HIP_Y - OV:, :] = a[HIP_Y - OV:, :]
        out = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        out.alpha_composite(Image.fromarray(lower, "RGBA"))
        u = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        u.alpha_composite(Image.fromarray(upper, "RGBA"), (0, dy))
        out.alpha_composite(u)
        return out

    for r in range(4):
        for c in range(4):
            f = breathe(rows[r], offsets[c])
            sheet.alpha_composite(f, (c * FW, r * FH))
    p = os.path.join(a.out_dir, "player_shenqingya.png")
    sheet.save(p)
    print("saved", p, sheet.size)

    #   run + idle reuse the same four views (no frame animation needed)
    sheet.save(os.path.join(a.out_dir, "player_shenqingya_idle.png"))
    rsheet = Image.new("RGBA", (FW * 6, FH * 4), (0, 0, 0, 0))
    for r in range(4):
        for c in range(6):
            f = breathe(rows[r], offsets[c % 4])
            rsheet.alpha_composite(f, (c * FW, r * FH))
    rsheet.save(os.path.join(a.out_dir, "player_shenqingya_run.png"))
    print("saved run + idle")

    for r, n in enumerate(("down", "left", "right", "up")):
        m = np.asarray(rows[r])[:, :, 3] > 8
        feet = int(np.where(m.any(axis=1))[0][-1]) if m.any() else -1
        xs = np.where(m.any(axis=0))[0]
        print("  %-6s foot=%d width=%d" % (n, feet, xs[-1] - xs[0] + 1))


if __name__ == "__main__":
    main()
