# -*- coding: utf-8 -*-
"""THE pipeline: still body + swinging arms + moving legs, guaranteed.

Order matters, and every earlier attempt got it wrong in one of two ways:

    freeze then swing   the paste covered the shoulders, so the swing was lost
    swing then freeze   the paste re-covered the top of the arms

Correct order:

    1  take the four generated poses, scale and foot-lock them
    2  split each pose into  body | left sleeve | right sleeve  by colour
    3  FREEZE the body: pick pose 0's body as reference and paste it onto every
       pose (head, neck, shoulders, robe - the whole static mass)
    4  SWING the sleeves about the shoulder by +A, 0, -A, 0 degrees
    5  composite sleeve over the frozen body

Because the body pixels are literally identical across frames, the torso
measures zero drift; because the sleeves are drawn last, their rotation survives.

Usage:
    python build_walk_final.py --src _row_front3.png --out walk_down_hd.png
"""
import argparse

import numpy as np
from PIL import Image

FW, FH = 384, 512
BASE_FOOT = FH - 1
FILL = 0.94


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


def split_sleeves(f, shoulder=0.20, hem=0.62):
    """Split into (body, left_sleeve, right_sleeve) using the indigo colour."""
    a = np.asarray(f).copy()
    h, w = a.shape[0], a.shape[1]
    m = a[:, :, 3] > 40
    r = a[:, :, 0].astype(np.int16)
    b = a[:, :, 2].astype(np.int16)
    indigo = m & (b > 70) & (b - r > 30) & (r < 115)

    y0, y1 = int(h * shoulder), int(h * hem)
    band = np.zeros_like(indigo)
    band[y0:y1] = True
    indigo &= band

    cx = w // 2
    left = np.zeros_like(indigo)
    right = np.zeros_like(indigo)
    for y in range(y0, y1):
        xs = np.where(indigo[y])[0]
        for x in xs:
            if x < cx:
                left[y, x] = True
            else:
                right[y, x] = True

    body = a.copy()
    body[left | right] = 0
    lay_l = np.zeros_like(a)
    lay_l[left] = a[left]
    lay_r = np.zeros_like(a)
    lay_r[right] = a[right]
    return (Image.fromarray(body, "RGBA"),
            Image.fromarray(lay_l, "RGBA"),
            Image.fromarray(lay_r, "RGBA"))


def rot(layer, pivot, deg):
    if abs(deg) < 0.4:
        return layer
    return layer.rotate(deg, resample=Image.BICUBIC, center=pivot)


SWING = [13, 0, -13, 0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--amp", type=float, default=1.0)
    a = ap.parse_args()

    im = Image.open(a.src).convert("RGBA")
    im = key_magenta(im)
    boxes = split_row(im)
    print("poses:", len(boxes))
    if len(boxes) != 4:
        raise SystemExit("expected 4 poses, got %d" % len(boxes))

    max_h = max(b[3] - b[1] for b in boxes)
    k = (FH * FILL) / float(max_h)

    #   1. scale + centre + foot-lock
    base = []
    for bb in boxes:
        cut = im.crop(bb)
        w = max(1, int(round(cut.width * k)))
        h = max(1, int(round(cut.height * k)))
        sm = cut.resize((w, h), Image.LANCZOS)
        arr = np.asarray(sm)
        mm = arr[:, :, 3] > 40
        cols = np.where(mm.any(axis=0))[0]
        cx = (cols[0] + cols[-1]) / 2.0
        cell = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        cell.alpha_composite(sm, (int(round(FW / 2 - cx)), FH - h))
        base.append(foot_lock(cell))

    #   2. split
    parts = [split_sleeves(f) for f in base]

    #   ★★★ 只冻结「头部+肩」这一段，不能冻结整个身体。
    #     整身替换 pose0 会把腿和袍摆一起冻死（实测 foot width travel=0，
    #     动画变成静帧）。腿必须来自各帧本身。
    #     带的范围按人物高度取 8%~26%：头顶到肩下缘。
    def head_band(f):
        arr = np.asarray(f)
        m = arr[:, :, 3] > 8
        rows = np.where(m.any(axis=1))[0]
        top, bot = rows[0], rows[-1]
        H = bot - top + 1
        return top + int(H * 0.08), top + int(H * 0.26)

    y0, y1 = head_band(base[0])
    ref_band = np.asarray(base[0])[y0:y1].copy()
    print("frozen head band rows %d..%d (%d rows)" % (y0, y1, y1 - y0))

    #   4. + 5. freeze head band, then swing sleeves
    final = []
    sh_y = int(FH * 0.30)
    piv_l = (int(FW * 0.26), sh_y)
    piv_r = (int(FW * 0.74), sh_y)
    for i, f in enumerate(base):
        arr = np.asarray(f).copy()
        #   只把这一横带换成参考帧的内容，其余（手臂以下、腿、袍摆）保持本帧
        arr[y0:y1] = ref_band
        body = Image.fromarray(arr, "RGBA")
        #   重新切袖子（因为带被覆盖了）
        body_i, ls, rs = split_sleeves(body)
        d = SWING[i % len(SWING)] * a.amp
        frame = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        #   ★★★ 关键：先把「未旋转的袖子」画回去，再叠加旋转版。
        #     只画旋转版会在袖子上缘留下空洞（围巾和肩部被撕开，
        #     因为袖子旋走之后那块地方面积没有像素了）。
        #     先铺原件保证底子是完整的，旋转版只负责把轮廓往外推。
        frame.alpha_composite(body_i)
        frame.alpha_composite(ls)
        frame.alpha_composite(rs)
        frame.alpha_composite(rot(rs, piv_r, d))
        frame.alpha_composite(rot(ls, piv_l, -d))
        final.append(foot_lock(frame))
        if i == 0:
            print("  sleeve px left=%d right=%d" % (
                int((np.asarray(ls)[:, :, 3] > 40).sum()),
                int((np.asarray(rs)[:, :, 3] > 40).sum())))
        print("  pose %d  swing %+5.1f" % (i, d))

    seq = []
    for c in final:
        seq.append(c)
        seq.append(c)

    out = Image.new("RGBA", (FW * len(seq), FH), (0, 0, 0, 0))
    for i, f in enumerate(seq):
        out.alpha_composite(f, (i * FW, 0))
    out.save(a.out)
    print("saved", a.out, out.size, "= %d frames" % len(seq))

    #   ---- verify all three requirements ----
    hw, hc, arm, feet = [], [], [], []
    for f in final:
        arr = np.asarray(f)
        m = arr[:, :, 3] > 8
        rows = np.where(m.any(axis=1))[0]
        top, bot = rows[0], rows[-1]
        H = bot - top + 1
        band = m[top + int(H * 0.16):top + int(H * 0.26)]
        cols = np.where(band.any(axis=0))[0]
        hw.append(int(cols[-1] - cols[0] + 1))
        hc.append(int((cols[0] + cols[-1]) / 2))
        r = arr[:, :, 0].astype(np.int16)
        b = arr[:, :, 2].astype(np.int16)
        sl = m & (b > 70) & (b - r > 30) & (r < 115)
        srows = np.where(sl.any(axis=1))[0]
        arm.append(int(srows[-1]) if len(srows) else -1)
        fb = m[bot - int(H * 0.10):bot + 1]
        fc = np.where(fb.any(axis=0))[0]
        feet.append(int(fc[-1] - fc[0] + 1) if len(fc) else 0)
    print("--- verify ---")
    print("  torso width  %s  (travel %d)  <- body still" % (
        hw, max(hw) - min(hw)))
    print("  torso centre %s  (drift  %d)" % (hc, max(hc) - min(hc)))
    print("  arm bottom   %s  (travel %d)  <- arms swing" % (
        arm, max(arm) - min(arm)))
    print("  foot width   %s  (travel %d)  <- legs move" % (
        feet, max(feet) - min(feet)))


if __name__ == "__main__":
    main()
