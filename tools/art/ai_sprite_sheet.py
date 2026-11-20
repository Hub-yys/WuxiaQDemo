# -*- coding: utf-8 -*-
"""Turn an AI-generated sprite (flat chroma backdrop) into a Godot sprite sheet.

The local Qwen-Image-2.1 model produces a clean single figure on a flat
magenta #FF00FF field in about 30 s. This script:

1. keys out the magenta backdrop (with a tolerance band and edge cleanup),
2. crops to the figure,
3. resizes to the target frame keeping the engine's 4:5 contract,
4. quantises to a small palette **without** destroying the block structure
   (the model already drew pixel clusters; we must not re-introduce gradients),
5. writes a 4-direction sheet.

Colour counting matters: the model emits anti-aliased edges even when asked not
to, so a light quantise is still needed - but the run length stays high because
the source is already blocky.

Usage:
    python ai_sprite_sheet.py --src ai.png --out sheet.png [--frame 128x160]
"""
import argparse
import os

import numpy as np
from PIL import Image


def key_magenta(img, tol=110):
    """Remove the chroma backdrop by measuring its actual colour.

    The model does not emit textbook #FF00FF: measured (254, 7, 161) on a
    768x768 render - R high, G near zero, B around 160. Assuming #FF00FF and
    matching with a fixed distance fails outright (background stays, fill=100%).

    So sample the four corners, take their median as the backdrop colour, and
    key everything within `tol` of that.
    """
    a = np.asarray(img.convert("RGB")).astype(np.int16)
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    h, w = a.shape[0], a.shape[1]
    corners = np.array([a[2, 2], a[2, w - 3], a[h - 3, 2], a[h - 3, w - 3]])
    bgc = np.median(corners, axis=0)
    d = np.abs(a - bgc[None, None, :]).sum(axis=2)
    bg = d < tol
    #   broad magenta family as a safety net (R high, G low, B mid-high)
    bg |= (r > 170) & (g < 90) & (b > 110)
    alpha = np.where(bg, 0, 255).astype(np.uint8)
    out = np.dstack([np.asarray(img.convert("RGB")), alpha])
    return Image.fromarray(out, "RGBA")


def despeckle(img, passes=1):
    """Remove isolated magenta fringes left by the chroma key.

    The model paints anti-aliased pixels along the silhouette even when asked
    for hard edges; those blend to a pinkish fringe that survives keying.
    Any opaque pixel whose colour is still magenta-ish becomes transparent.
    """
    a = np.asarray(img).copy()
    r = a[:, :, 0].astype(np.int16)
    g = a[:, :, 1].astype(np.int16)
    b = a[:, :, 2].astype(np.int16)
    mag = (r > 120) & (g < 100) & (b > 80) & (r - g > 60) & (b - g > 20)
    for _ in range(passes):
        #   only kill pixels that are on or near the silhouette edge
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


def trim(img, thr=16):
    a = np.asarray(img)
    m = a[:, :, 3] > thr
    if not m.any():
        return img
    rows = np.where(m.any(axis=1))[0]
    cols = np.where(m.any(axis=0))[0]
    return img.crop((cols[0], rows[0], cols[-1] + 1, rows[-1] + 1))


def quantize_hard(img, colors=40):
    """Median-cut palette + nearest-colour mapping (no dithering)."""
    rgb = img.convert("RGB")
    q = rgb.quantize(colors=colors, method=Image.MEDIANCUT,
                     dither=Image.Dither.NONE)
    pal = np.array(q.getpalette()[:colors * 3], np.int32).reshape(-1, 3)
    ids = np.asarray(q).astype(np.int32)
    a = np.asarray(img).copy()
    a[:, :, :3] = pal[ids]
    return Image.fromarray(a, "RGBA")


def fit_frame(img, fw, fh, fill=0.92):
    """Scale so height fills `fill` of the frame, keep aspect, centre."""
    k = (fh * fill) / float(img.height)
    w = int(round(img.width * k))
    h = int(round(img.height * k))
    if w > fw - 2:
        k = (fw - 2) / float(img.width)
        w = fw - 2
        h = int(round(img.height * k))
    #   ★ NEAREST, not LANCZOS: the model already produced pixel clusters, and
    #   any smooth resampling re-introduces per-pixel gradients (run length
    #   collapses from ~5 to 1). Integer-ish scaling keeps the blocks intact.
    kk = max(1, int(round(k)))
    sm = img.resize((max(1, w // kk if kk > 1 else w), max(1, h // kk if kk > 1 else h)),
                    Image.NEAREST) if kk > 2 else img.resize((max(1, w), max(1, h)), Image.NEAREST)
    canvas = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
    canvas.alpha_composite(sm, ((fw - w) // 2, (fh - h) // 2))
    return canvas


def outline(img, color=(24, 20, 28)):
    a = np.asarray(img).copy()
    m = a[:, :, 3] > 40
    grown = m.copy()
    grown[1:, :] |= m[:-1, :]
    grown[:-1, :] |= m[1:, :]
    grown[:, 1:] |= m[:, :-1]
    grown[:, :-1] |= m[:, 1:]
    ring = grown & ~m
    a[ring] = (color[0], color[1], color[2], 255)
    return Image.fromarray(a, "RGBA")


def metrics(img):
    a = np.asarray(img)
    m = a[:, :, 3] > 8
    if not m.any():
        return {}
    runs = []
    for y in range(a.shape[0]):
        x = 0
        while x < a.shape[1]:
            if not m[y, x]:
                x += 1
                continue
            c = a[y, x, :3]
            n = 0
            while x < a.shape[1] and m[y, x] and (a[y, x, :3] == c).all():
                n += 1
                x += 1
            runs.append(n)
    rows = np.where(m.any(axis=1))[0]
    cols = np.where(m.any(axis=0))[0]
    return {
        "run_p50": float(np.percentile(runs, 50)) if runs else 0,
        "fill": 100.0 * (cols[-1] - cols[0] + 1) / a.shape[1],
        "h": int(rows[-1] - rows[0] + 1),
        "colors": int(len(np.unique(a[m][:, :3], axis=0))),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--frame", default="128x160")
    ap.add_argument("--colors", type=int, default=40)
    ap.add_argument("--fill", type=float, default=0.92)
    a = ap.parse_args()
    fw, fh = (int(v) for v in a.frame.lower().split("x"))

    img = Image.open(a.src).convert("RGBA")
    img = key_magenta(img)
    img = despeckle(img, 2)
    img = trim(img)
    img = quantize_hard(img, a.colors, )
    frame = fit_frame(img, fw, fh, a.fill)
    frame = outline(frame)

    m = metrics(frame)
    print("frame metrics:", m)

    #   left/right/up derived by mirroring the single view
    sheet = Image.new("RGBA", (fw * 4, fh * 4), (0, 0, 0, 0))
    views = [frame,
             frame.transpose(Image.FLIP_LEFT_RIGHT),
             frame,
             frame.transpose(Image.FLIP_LEFT_RIGHT)]
    for r, v in enumerate(views):
        for c in range(4):
            sheet.alpha_composite(v, (c * fw, r * fh))
    sheet.save(a.out)
    print("saved", a.out, sheet.size)


if __name__ == "__main__":
    main()
