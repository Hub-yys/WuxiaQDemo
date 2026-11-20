# -*- coding: utf-8 -*-
"""png2pixel — turn ONE illustration into a Godot-ready pixel sprite sheet.

## Why this exists (10 rounds of failure distilled)

We spent ten rounds downscaling a 400x500 thick-paint portrait into a 128x160
sprite. Every attempt read as a smudge. The measured reason:

    same-colour run length   ours p50 = 1   NPC p50 = 5
    colour count             141  - 228     227

A 1px run means essentially every pixel differs from its neighbour. Downscaling
a painting preserves its micro-variation, so the result is a *small painting*,
not pixel art. No amount of palette limiting fixes that: the underlying
structure is still per-pixel gradient.

## The method that does work: segment, then redraw

1. **Segment** the art into a small number of colour regions (10-12 median-cut
   classes is the sweet spot: measured 7 regions above 2% of the figure, the
   largest only 19% - i.e. white robe / indigo scarf / hair / skin / belt /
   shadow / highlight).
2. **Snap each region's outline to a block grid** (5px for body, 2px for the
   face) - this is what creates the 5px run length.
3. **Fill each region with a small number of tones** ordered by its own
   luminance range, instead of keeping the source's per-pixel gradients.
4. **Outline** the resulting silhouette.

The result is a mosaic built out of blocks, which is what a hand-drawn sprite
is; it is not a filtered photograph.

## Usage

    python png2pixel.py --src portrait.png --out sprite.png \
        --frame 128x160 --colors 10

Outputs a 4-direction sheet in the layout the project's player.gd expects.
"""
import argparse
import os

import numpy as np
from PIL import Image


# ---------------------------------------------------------------- helpers
def _alpha_trim(img, thr=24):
    a = np.asarray(img)
    m = a[:, :, 3] > thr
    if not m.any():
        return img
    rows = np.where(m.any(axis=1))[0]
    cols = np.where(m.any(axis=0))[0]
    return img.crop((cols[0], rows[0], cols[-1] + 1, rows[-1] + 1))


def _segment(img, colors):
    """Median-cut segmentation. Returns (label array, region palette)."""
    rgb = img.convert("RGB")
    q = rgb.quantize(colors=colors, method=Image.MEDIANCUT,
                     dither=Image.Dither.NONE)
    ids = np.asarray(q).astype(np.int32)
    pal = np.array(q.getpalette()[:colors * 3], np.int32).reshape(-1, 3)
    return ids, pal


def _snap_regions(ids, mask, cell):
    """Majority-vote each `cell`x`cell` block within `mask`."""
    h, w = ids.shape
    out = ids.copy()
    for by in range(0, h, cell):
        for bx in range(0, w, cell):
            blk = ids[by:by + cell, bx:bx + cell]
            m = mask[by:by + cell, bx:bx + cell]
            if m.sum() < 2:
                continue
            vals = blk[m]
            u, c = np.unique(vals, return_counts=True)
            out[by:by + cell, bx:bx + cell] = u[c.argmax()]
    return out


def _tones_for_region(ids, region_id, src_lum, mask, tones):
    """Pick `tones` flat colours spanning this region's luminance range."""
    sel = (ids == region_id) & mask
    if sel.sum() == 0:
        return []
    lums = src_lum[sel]
    if lums.size < tones:
        return [float(np.median(lums))]
    qs = np.linspace(5, 95, tones)
    return [float(np.percentile(lums, q)) for q in qs]


def _apply_tones(ids, snap, src_lum, mask, pal, tones_per_region):
    """Recolour: inside each region, quantise luminance to that region's tones."""
    out = np.zeros(ids.shape + (3,), np.uint8)
    out[:] = pal[0].astype(np.uint8)
    for rid in np.unique(snap[mask]):
        sel = (snap == rid) & mask
        if sel.sum() == 0:
            continue
        tones = _tones_for_region(ids, rid, src_lum, mask, tones_per_region)
        if not tones:
            continue
        base = pal[int(rid)].astype(np.float64)
        lums = src_lum[sel]
        #   assign each pixel to the nearest tone, then colour = base scaled by
        #   (tone / base_lum) so the region keeps its hue but loses gradients
        base_l = max(1.0, base.mean())
        idx = np.abs(lums[:, None] - np.array(tones)[None, :]).argmin(axis=1)
        chosen = np.array(tones)[idx]
        scale = (chosen / base_l)[:, None]
        cols = np.clip(base[None, :] * scale, 0, 255).astype(np.uint8)
        out[sel] = cols
    return out


def _resnap_colours(rgb, mask, cell, face_cell, face_bottom):
    """Majority-vote the *final colours* inside each block.

    `_apply_tones` works per pixel, so it breaks the block structure built by
    `_snap_regions` (a block can end up with several tones). Voting the colour
    back to one flat value per block is what yields the ~5px run length that
    hand-drawn sprites have.
    """
    h, w = mask.shape
    out = rgb.copy()
    for (y0, y1, c) in ((0, min(face_bottom, h), face_cell),
                        (min(face_bottom, h), h, cell)):
        if y1 <= y0:
            continue
        for by in range(y0, y1, c):
            for bx in range(0, w, c):
                yb, xb = min(by + c, y1), min(bx + c, w)
                blk = rgb[by:yb, bx:xb]
                m = mask[by:yb, bx:xb]
                if m.sum() < 2:
                    continue
                px = blk[m]
                #   most frequent exact colour in the block
                u, cnt = np.unique(px.reshape(-1, 3), axis=0, return_counts=True)
                out[by:yb, bx:xb] = u[cnt.argmax()]
    return out


def _outline(rgb, mask, color=(27, 29, 37)):
    """1px hard outline around the silhouette."""
    m = mask.copy()
    grown = m.copy()
    grown[1:, :] |= m[:-1, :]
    grown[:-1, :] |= m[1:, :]
    grown[:, 1:] |= m[:, :-1]
    grown[:, :-1] |= m[:, 1:]
    ring = grown & ~m
    out = rgb.copy()
    out[ring] = color
    return out, grown


def _mirror(rgb, alpha):
    return np.ascontiguousarray(rgb[:, ::-1]), np.ascontiguousarray(alpha[:, ::-1])


# ---------------------------------------------------------------- main conversion
def convert(src_path, out_path, frame=(128, 160), colors=10,
            body_cell=5, face_cell=2, face_ratio=0.28, tones=3):
    """Convert one illustration into a 4-direction pixel sprite sheet."""
    src = Image.open(src_path).convert("RGBA")
    src = _alpha_trim(src)
    fw, fh = frame

    #   Scale by the SHOULDER span, not the bounding box: the portrait's widest
    #   point is the outstretched sleeves, while the chest is narrower, so
    #   fitting the bbox made the figure come out at 47% of the frame width.
    sa = np.asarray(src)
    sm = sa[:, :, 3] > 40
    sh = sm.shape[0]
    band = sm[int(sh * 0.20):int(sh * 0.35)]
    spans = [np.where(r)[0] for r in band if r.any()]
    shoulder = max((s_[ -1] - s_[0] + 1) for s_ in spans) if spans else src.width
    k = (fw * 0.66) / float(max(1, shoulder))
    target_w = int(round(src.width * k))
    target_h = int(round(src.height * k))
    #   keep room for synthesised legs
    if target_h > fh * 0.80:
        k *= (fh * 0.80) / float(target_h)
        target_h = int(round(src.height * k))
        target_w = int(round(src.width * k))
    small = src.resize((target_w, target_h), Image.BOX)
    ta = np.asarray(small).astype(np.int32)
    mask = ta[:, :, 3] > 40
    src_lum = ta[:, :, :3].mean(axis=2)

    ids, pal = _segment(small, colors)
    face_bottom = int(round(target_h * face_ratio))

    #   two-tier block snap: fine on the head, coarse on the body
    snap = ids.copy()
    snap[:face_bottom] = _snap_regions(ids[:face_bottom], mask[:face_bottom],
                                       face_cell)
    snap[face_bottom:] = _snap_regions(ids[face_bottom:], mask[face_bottom:],
                                       body_cell)

    rgb = _apply_tones(ids, snap, src_lum, mask, pal, tones)
    #   restore block structure after the per-pixel tone pass
    rgb = _resnap_colours(rgb, mask, body_cell, face_cell, face_bottom)
    rgb, grown = _outline(rgb, mask)
    alpha = (grown * 255).astype(np.uint8)

    #   --- synthesise legs ---
    #   ★ The hem must read as a ROBE, not a rectangle: sample the torso's own
    #     block colours (so the palette matches) and build a tapered hem with a
    #     centre seam and two boots. A flat rectangle is what a "box" looks like.
    rows_a = np.where(alpha.max(axis=1) > 40)[0]
    body_bottom = int(rows_a[-1]) + 1 if len(rows_a) else target_h
    target_h = body_bottom
    leg_h = max(0, int(round((fh * 0.94) - body_bottom - 2)))

    if leg_h > 6:
        #   torso band -> robe width + the two dominant hem colours
        band_y0 = int(body_bottom * 0.30)
        band_y1 = max(band_y0 + 2, int(body_bottom * 0.50))
        band_a = alpha[band_y0:band_y1]
        xs = np.where(band_a.max(axis=0) > 40)[0]
        x_lo, x_hi = (int(xs[0]), int(xs[-1])) if len(xs) else (0, target_w - 1)
        robe_w = max(10, x_hi - x_lo + 1)
        band_px = rgb[band_y0:band_y1][band_a > 40]
        if len(band_px):
            _l = band_px.mean(axis=1)
            _bright = band_px[_l >= np.percentile(_l, 55)]
            if len(_bright):
                band_px = _bright
        if len(band_px):
            u, c = np.unique(band_px.reshape(-1, 3), axis=0, return_counts=True)
            order = np.argsort(-c)
            main_col = u[order[0]].astype(np.float32)
            alt_col = u[order[1]].astype(np.float32) if len(order) > 1 else main_col * 0.80
        else:
            main_col = np.array((205, 205, 210), np.float32)
            alt_col = np.array((165, 170, 180), np.float32)

        extra_rgb = np.zeros((leg_h, target_w, 3), np.uint8)
        extra_a = np.zeros((leg_h, target_w), np.uint8)
        cxm = (x_lo + x_hi) // 2

        for i in range(leg_h):
            u_ = i / float(max(1, leg_h - 1))
            #   taper: robe narrows to ~62% then the boots take over
            hw = int(round(robe_w * 0.5 * (1.0 - 0.38 * u_)))
            l, r_ = max(0, cxm - hw), min(target_w - 1, cxm + hw)
            #   body of the hem: main colour, darkening with depth
            fade = 1.0 - 0.42 * u_
            extra_rgb[i, l:r_ + 1] = np.clip(main_col * fade, 0, 255).astype(np.uint8)
            #   two side panels in the alt colour (reads as folds)
            side = max(2, int(round((r_ - l) * 0.16)))
            extra_rgb[i, l:l + side] = np.clip(alt_col * fade, 0, 255).astype(np.uint8)
            extra_rgb[i, r_ - side + 1:r_ + 1] = np.clip(alt_col * fade * 0.85, 0, 255).astype(np.uint8)
            extra_a[i, l:r_ + 1] = 255

        #   centre seam
        seam_w = max(1, robe_w // 26)
        for i in range(leg_h):
            u_ = i / float(max(1, leg_h - 1))
            hw = int(round(robe_w * 0.5 * (1.0 - 0.38 * u_)))
            l, r_ = max(0, cxm - hw), min(target_w - 1, cxm + hw)
            extra_rgb[i, cxm - seam_w:cxm + seam_w + 1] = np.clip(
                alt_col * 0.72, 0, 255).astype(np.uint8)

        #   boots (last ~20% of the leg height)
        bh = max(4, int(leg_h * 0.22))
        bw = max(6, int(round(robe_w * 0.30)))
        gap = max(1, int(round(robe_w * 0.03)))
        for i in range(bh):
            yy = leg_h - bh + i
            for side_i in (-1, 1):
                x0 = cxm + side_i * gap - (bw if side_i < 0 else 0)
                x1 = x0 + bw
                x0 = max(0, x0); x1 = min(target_w, x1)
                if x1 > x0:
                    extra_rgb[yy, x0:x1] = (52, 40, 32)
                    extra_a[yy, x0:x1] = 255
        rgb = np.vstack([rgb[:body_bottom], extra_rgb])
        alpha = np.vstack([alpha[:body_bottom], extra_a])
        target_h = body_bottom + leg_h

    #   place into the frame
    canvas = np.zeros((fh, fw, 4), np.uint8)
    y0 = 2
    x0 = (fw - target_w) // 2
    h = min(target_h, fh - y0)
    w = min(target_w, fw - x0)
    canvas[y0:y0 + h, x0:x0 + w, :3] = rgb[:h, :w]
    canvas[y0:y0 + h, x0:x0 + w, 3] = alpha[:h, :w]

    down = Image.fromarray(canvas, "RGBA")
    #   left / right / up are derived from the single front view
    left = down.transpose(Image.FLIP_LEFT_RIGHT)
    right = down
    up = down.transpose(Image.FLIP_LEFT_RIGHT)

    sheet = Image.new("RGBA", (fw * 4, fh * 4), (0, 0, 0, 0))
    for r, im in enumerate((down, left, right, up)):
        for c in range(4):
            sheet.alpha_composite(im, (c * fw, r * fh))
    sheet.save(out_path)
    print("saved", out_path, sheet.size)
    return sheet


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--frame", default="128x160")
    ap.add_argument("--colors", type=int, default=10)
    ap.add_argument("--body-cell", type=int, default=5)
    ap.add_argument("--face-cell", type=int, default=2)
    ap.add_argument("--face-ratio", type=float, default=0.28)
    ap.add_argument("--tones", type=int, default=3)
    a = ap.parse_args()
    fw, fh = (int(v) for v in a.frame.lower().split("x"))
    convert(a.src, a.out, (fw, fh), a.colors, a.body_cell, a.face_cell,
            a.face_ratio, a.tones)


if __name__ == "__main__":
    main()
