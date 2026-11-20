# -*- coding: utf-8 -*-
"""Build a front walk where the TORSO is pinned and the ARMS + LEGS move.

## The deadlock

Every generation route failed the same way:

    H3 video        torso rocks 16 px, arms freeze       <- body swings
    Qwen still row  torso 13 px, hands 10 px, legs 13 px <- everything moves a
                                                            little, nothing reads

The reason the arms never swing convincingly is that a front-view arm swing is
mostly foreshortening: the forearm comes toward the camera and back, so there is
very little lateral pixel travel for the model to latch onto.

## This file stops asking the generator

Take the approved front stills, then drive the three moving parts mechanically:

    torso   frozen: horizontally scaled and centred to one width, every frame
    arms    swung about the shoulder, in opposition, following the leg phase
    legs    taken from the generator - only the lower band is kept moving

The arm layer is isolated by colour (deep indigo sleeve), and it is moved as a
whole slab, so there is no seam and no repainting.

Usage:
    python build_front_walk.py --src _row_front3.png --out walk_down_hd.png
"""
import argparse
import os

import numpy as np
from PIL import Image

FW, FH = 384, 512
BASE_FOOT = FH - 1
FILL = 0.94

#   ★ 躯干带的选取必须按视角分别定：
#     正面  16%~26%: 脖子到肩，袖子垂下来不遮挡（实测波动 2px）
#     背面  10%~20%: 后脑到后肩，袍摆和手臂都在更下面（实测波动 2px）
#     用一条带子套两个视角会失败：背面 22% 起就是手臂，波动 18px。
TORSO_TOP = 0.16
TORSO_BOT = 0.26
SHOULDER = 0.30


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


def split_row(im, expect=4, min_gap=25):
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


def sleeve_layers(f):
    """Split into (body, left_sleeve, right_sleeve) by the indigo colour."""
    a = np.asarray(f).copy()
    h, w = a.shape[0], a.shape[1]
    m = a[:, :, 3] > 40
    r = a[:, :, 0].astype(np.int16)
    g = a[:, :, 1].astype(np.int16)
    b = a[:, :, 2].astype(np.int16)
    indigo = m & (b > 70) & (b - r > 30) & (r < 115)

    y0 = int(h * 0.20)
    y1 = int(h * 0.60)
    band = np.zeros_like(m)
    band[y0:y1] = True
    indigo = indigo & band

    #   the sleeve region of this outfit is one connected slab per side; split
    #   at the body centre
    cx = w // 2
    left = np.zeros_like(m)
    right = np.zeros_like(m)
    for y in range(y0, y1):
        xs = np.where(indigo[y])[0]
        for x in xs:
            if x < cx:
                left[y, x] = True
            else:
                right[y, x] = True

    body_l = a.copy()
    body_l[left | right] = 0
    lay_l = np.zeros_like(a)
    lay_l[left] = a[left]
    lay_r = np.zeros_like(a)
    lay_r[right] = a[right]
    return (Image.fromarray(body_l, "RGBA"),
            Image.fromarray(lay_l, "RGBA"),
            Image.fromarray(lay_r, "RGBA"))


def rot(layer, pivot, deg):
    if abs(deg) < 0.4:
        return layer
    return layer.rotate(deg, resample=Image.BICUBIC, center=pivot)


def foot_lock(f, baseline=BASE_FOOT):
    m = np.asarray(f)[:, :, 3] > 8
    if not m.any():
        return f
    foot = int(np.where(m.any(axis=1))[0][-1])
    shift = baseline - foot
    if shift:
        g = Image.new("RGBA", f.size, (0, 0, 0, 0))
        g.alpha_composite(f, (0, shift))
        return g
    return f


def torso_box(f):
    a = np.asarray(f)
    m = a[:, :, 3] > 40
    h = a.shape[0]
    y0, y1 = int(h * TORSO_TOP), int(h * TORSO_BOT)
    band = m[y0:y1]
    cols = np.where(band.any(axis=0))[0]
    if len(cols) == 0:
        return None
    return cols[0], cols[-1], y0, y1


#   per-pose arm swing in degrees (shoulder pivot). Alternates with the legs.
SWING = [11, 0, -11, 0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--amp", type=float, default=1.0)
    ap.add_argument("--torso", default="0.16,0.26",
                    help="top,bottom fractions for the freeze band")
    a = ap.parse_args()

    global TORSO_TOP, TORSO_BOT
    TORSO_TOP, TORSO_BOT = [float(v) for v in a.torso.split(",")]

    im = Image.open(a.src).convert("RGBA")
    im = key_magenta(im)
    boxes = split_row(im)
    print("poses:", len(boxes))
    if len(boxes) != 4:
        raise SystemExit("expected 4 poses, got %d" % len(boxes))

    max_h = max(b[3] - b[1] for b in boxes)
    k = (FH * FILL) / float(max_h)

    base = []
    for bb in boxes:
        cut = im.crop(bb)
        w = max(1, int(round(cut.width * k)))
        h = max(1, int(round(cut.height * k)))
        sm = cut.resize((w, h), Image.LANCZOS)
        cell = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        a_arr = np.asarray(sm)
        mm = a_arr[:, :, 3] > 40
        cols = np.where(mm.any(axis=0))[0]
        cx = (cols[0] + cols[-1]) / 2.0
        cell.alpha_composite(sm, (int(round(FW / 2 - cx)), FH - h))
        base.append(foot_lock(cell))

    #   ★ freeze the torso: one width, one centre, every pose
    tboxes = [torso_box(f) for f in base]
    widths = [b[1] - b[0] + 1 for b in tboxes if b]
    ref_w = int(round(np.median(widths)))
    print("torso widths %s -> target %d" % (widths, ref_w))

    frozen = []
    for i, f in enumerate(base):
        b = tboxes[i]
        if b is None:
            frozen.append(f)
            continue
        x0, x1, y0, y1 = b
        kk = ref_w / float(x1 - x0 + 1)
        arr = np.asarray(f).copy()
        slab = np.zeros_like(arr)
        slab[y0:y1] = arr[y0:y1]
        rest = arr.copy()
        rest[y0:y1] = 0
        slab_im = Image.fromarray(slab, "RGBA")
        mid = int(round((x0 + x1) / 2.0))
        half = int(round(FW * 0.5 / kk)) + 2
        win = slab_im.crop((max(0, mid - half), y0, min(FW, mid + half), y1))
        nw = max(1, int(round(win.width * kk)))
        win = win.resize((nw, win.height), Image.LANCZOS)
        out = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        out.alpha_composite(Image.fromarray(rest, "RGBA"))
        out.alpha_composite(win, (int(round(FW / 2 - nw / 2)), y0))
        frozen.append(foot_lock(out))

    #   ★ swing the arms on top of the frozen torso
    final = []
    for i, f in enumerate(frozen):
        body, ls, rs = sleeve_layers(f)
        d = SWING[i % len(SWING)] * a.amp
        sh_y = int(FH * SHOULDER)
        piv_l = (int(FW * 0.28), sh_y)
        piv_r = (int(FW * 0.72), sh_y)
        frame = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        frame.alpha_composite(body)
        frame.alpha_composite(rot(rs, piv_r, d))
        frame.alpha_composite(rot(ls, piv_l, -d))
        final.append(foot_lock(frame))
        ln = int((np.asarray(ls)[:, :, 3] > 40).sum())
        rn = int((np.asarray(rs)[:, :, 3] > 40).sum())
        if i == 0:
            print("  sleeve px left=%d right=%d" % (ln, rn))
        print("  pose %d  arm swing %+5.1f deg" % (i, d))

    seq = []
    for c in final:
        seq.append(c)
        seq.append(c)

    out = Image.new("RGBA", (FW * len(seq), FH), (0, 0, 0, 0))
    for i, f in enumerate(seq):
        out.alpha_composite(f, (i * FW, 0))
    out.save(a.out)
    print("saved", a.out, out.size, "= %d frames" % len(seq))

    #   verify: torso constant, arms differ
    tw, tc, arm = [], [], []
    for f in final:
        b = torso_box(f)
        tw.append(b[1] - b[0] + 1)
        tc.append((b[0] + b[1]) / 2.0)
        _, ls, rs = sleeve_layers(f)
        m = np.asarray(ls)[:, :, 3] > 40
        rows = np.where(m.any(axis=1))[0]
        arm.append(int(rows[-1]) if len(rows) else -1)
    print("torso width %s (travel %d)" % (tw, max(tw) - min(tw)))
    print("torso centre %s (drift %.0f)" % ([round(c) for c in tc],
                                             max(tc) - min(tc)))
    print("left sleeve bottom %s (travel %d)" % (arm, max(arm) - min(arm)))


if __name__ == "__main__":
    main()
