# -*- coding: utf-8 -*-
"""hd_char_portrait.py v2 —— 修尺寸链：头单独贴、上身裁 alpha、袍摆收窄。

## v1 的三个错误（实测宽度剖面 y36..156）

    y36..96   上身 10→33px   ← 太窄（含透明边）
    y100..132 袍摆 54px      ← 比上身宽 60%
    y136..156 腿 35px

1. **头被贴了两次**：`build_upper` 返回的图**含头**（`CROP_BODY` 从 y62 开始
   = 头顶），而 `compose_down` 把它贴在 `CHIN-2=34` → 头落在 34..68。
   → 拆成 `build_head`（头）与 `build_torso`（躯干，从立绘 y190 起）。

2. **上身宽度被透明边吃掉了**：`CROP_BODY=(95,62,265,414)` 里左右各有
   十几列透明。BOX 缩放后透明也算宽度。
   → 先 `crop` 到 alpha 边界再缩放。

3. **袍摆比上身宽**：立绘袍摆与肩同宽，我做成 54 vs 33。
   → 袍摆半宽 `HEM_HW = 21`（宽 43），与上身的 44 对齐。

## 正确尺寸链（全部从立绘实测归一化）

    立绘：头宽 91 / 头高 128 / 肩宽 260 / 上半身 352
    目标：头宽 24 → 缩放 0.264
          头高 34 ✓  肩宽 69 → **压到 44**（帧宽限制）
          上半身 93 ✓

    y  2..36   头（立绘头降采样 24×34）
    y 34..96   躯干（立绘 y190..414 降采样，宽 44）
    y 96..132  袍摆（程序化，半宽 21）
    y132..156  腿脚（程序化）
"""
import os
import numpy as np
from PIL import Image

APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT_DIR = os.path.join(APP, "godot", "assets", "char")
FW, FH = 128, 160
COLS, ROWS = 4, 4
RUN_COLS = 6
DIRS = ("down", "left", "right", "up")

CROP_HEAD = (101, 62, 192, 190)      # 头 91×128
CROP_TORSO = (95, 186, 265, 414)     # 躯干（不含头）170×228

HEAD_TOP = 2
CHIN = 40
SHOULDER_Y = 52
WAIST_Y = 108
HEM_Y = 134
FOOT_Y = 156

INK = (27, 29, 37)
ROBE = ((232, 231, 230), (214, 213, 214), (194, 193, 198),
        (172, 171, 180), (146, 146, 158), (118, 120, 136), (92, 95, 112))
NEEDLE = ((152, 196, 234), (116, 160, 204), (82, 124, 172),
          (62, 98, 144), (46, 76, 118), (34, 58, 96), (24, 42, 74))
LEATHER = ((98, 78, 62), (80, 62, 49), (64, 49, 39), (50, 38, 30))


def quant(img, n):
    a = img.getchannel("A")
    q = img.convert("RGB").quantize(colors=n, method=Image.MEDIANCUT,
                                    dither=Image.Dither.NONE).convert("RGBA")
    q.putalpha(a)
    return q


def step_quantize(img, levels=6, keep_alpha=True):
    """**硬映射限色**：先求调色板，再把每个像素映射到最近的调色板色。

    ★★★ 这个函数换过三版，前两版都失败，记下来：

      v1（分档取中位数）：把每档像素的 RGB 中位数当该档颜色 →
        白袍档 (226,226,228) 和灰 (160,160,172) 平均成 (190,190,198)，
        **白没了**（实测 white 19.4% → 2.8%）。
      v2（向全图中位数靠拢 35%）：连色相一起拉，整图只剩灰蓝一个色系。

      v3（本版）：**调色板 + 硬映射**。
        1. `quant()` 求出 N 色调色板（中位切分，保留色相分布）
        2. 逐像素映射到**最近的**调色板色（不抖动）
        → 色数恰好 N，大色块内部纯色（p50=0），色相保留。
    """
    n = max(4, int(levels))
    a = np.asarray(img).astype(np.int32)
    alpha = a[:, :, 3]
    m = alpha > 40
    if not m.any():
        return img
    rgb = a[:, :, :3]
    #   1) 求调色板
    pal_img = img.convert("RGB").quantize(colors=n, method=Image.MEDIANCUT,
                                          dither=Image.Dither.NONE).convert("RGB")
    pal = np.unique(np.asarray(pal_img).reshape(-1, 3), axis=0).astype(np.int32)
    if len(pal) == 0:
        return img
    #   2) 硬映射：每个不透明像素 → 最近的调色板色（欧氏距离，逐色比）
    out = rgb.copy()
    flat = rgb[m]                                   # (P,3)
    #   逐调色板色算距离，取 argmin（P×N 可接受：最多 8000×24）
    d = ((flat[:, None, :] - pal[None, :, :]) ** 2).sum(axis=2)
    idx = d.argmin(axis=1)
    out[m] = pal[idx]
    res = np.dstack([np.clip(out, 0, 255).astype(np.uint8),
                     alpha.astype(np.uint8)])
    return Image.fromarray(res, "RGBA")


def autotrim(img, thr=24):
    """裁到 alpha 边界（去掉透明边，避免占宽度）。"""
    a = np.asarray(img)
    m = a[:, :, 3] > thr
    if not m.any():
        return img
    rows = np.where(m.any(axis=1))[0]
    cols = np.where(m.any(axis=0))[0]
    return img.crop((cols[0], rows[0], cols[-1] + 1, rows[-1] + 1))


def load_portrait():
    return Image.open(os.path.join(APP, "godot/assets/portrait/shenqingya.png")).convert("RGBA")


def downsample_with_highlights(img, tw, th, hi_thr=205, hi_gain=1.0,
                               w_cap=0.92):
    """BOX downscale, then re-inject the specular highlights it averaged away.

    The portrait has 4.1% of pixels above luminance 230; a BOX resize dilutes a
    1-2px specular into its neighbourhood, so the downscaled palette tops out
    around 194-211 and the surface reads flat (like paper).

    For each destination pixel we look at its source block: if the block's
    brightest pixel is above `hi_thr`, we blend the destination colour toward
    that bright pixel, weighted by how much of the block it covers.
    """
    src = img.convert("RGBA")
    a = np.asarray(src).astype(np.float32)
    sw, sh = a.shape[1], a.shape[0]
    small = src.resize((tw, th), Image.BOX)
    out = np.asarray(small).astype(np.float32).copy()

    lum_src = a[:, :, :3].mean(axis=2)
    alpha_src = a[:, :, 3]
    for ty in range(th):
        y0 = int(ty * sh / th)
        y1 = max(y0 + 1, int((ty + 1) * sh / th))
        for tx in range(tw):
            x0 = int(tx * sw / tw)
            x1 = max(x0 + 1, int((tx + 1) * sw / tw))
            blk = lum_src[y0:y1, x0:x1]
            ablk = alpha_src[y0:y1, x0:x1]
            if ablk.size == 0 or (ablk > 40).sum() == 0:
                continue
            mblk = ablk > 40
            vals = blk[mblk]
            if vals.size == 0:
                continue
            vmax = float(vals.max())
            if vmax < hi_thr:
                continue
            #   coverage = fraction of the block that is at/above threshold
            cov = float((vals >= hi_thr).sum()) / float(vals.size)
            #   ★★★ Blend toward a **genuine highlight**, not merely the block max.
            #     The head source has 14.6% of pixels above lum 175, but a 1px
            #     skin specular averaged with 10+ darker neighbours leaves the
            #     block max at 190-200 - so blending toward it never crosses 230.
            #     Lift the target luminance into the highlight band while keeping
            #     the block's own hue.
            iy, ix = np.unravel_index(np.argmax(np.where(mblk, blk, -1)), blk.shape)
            bright = a[y0 + iy, x0 + ix, :3].astype(np.float32)
            base = out[ty, tx, :3]
            base_L = float(base.mean())
            tgt_L = max(vmax, 232.0)
            if base_L > 1.0:
                bright = bright * (tgt_L / max(hi_thr, base_L, 1.0))
                bright = np.clip(bright, 0, 255)
                bright = bright * (tgt_L / max(1.0, bright.mean()))
                bright = np.clip(bright, 0, 255)
            w = min(w_cap, 0.60 + 0.32 * cov) * hi_gain
            out[ty, tx, :3] = base * (1.0 - w) + bright * w
    res = np.dstack([np.clip(out[:, :, :3], 0, 255).astype(np.uint8),
                     np.clip(out[:, :, 3], 0, 255).astype(np.uint8)])
    return Image.fromarray(res, "RGBA")


def build_head(por):
    """头：91×128 → 24×34。"""
    head = autotrim(por.crop(CROP_HEAD))
    #   Head: lower threshold + stronger gain. The head crop is mostly dark
    #   hair, and a 1px skin specular covers only ~1/16 of a 3.8x3.8 source
    #   block, so with hi_thr=200 the face stayed flat (0.7% vs 4.1%).
    #   9x check: gain 1.10 turned the whole face into one white slab
    #   (8.9% of head pixels above 230 vs 4.1% in the portrait).
    d = downsample_with_highlights(head, 30, 38, hi_thr=180,
                                   hi_gain=1.00, w_cap=0.72)
    #   ★ BOX 后先分档（去掉半调中间色），再限色（合并同档色）
    #   16 colours is too few: at 24x34 MEDIANCUT merges the dark eye
    #   pixels into the hair cluster and the mouth into the skin cluster,
    #   so the face collapses into one flat tone (9x check).
    return step_quantize(d, 26)          # 头：26 色


def build_torso(por, target_w=78, target_h=(WAIST_Y - CHIN + 3)):
    """躯干：170×228 → 44×64（先裁 alpha）。"""
    t = autotrim(por.crop(CROP_TORSO))
    d = downsample_with_highlights(t, target_w, target_h, hi_thr=190,
                                   hi_gain=0.90, w_cap=0.66)
    return quant(step_quantize(d, 6), 22)


def dilate(mask, px=1):
    cur = mask.copy()
    for _ in range(px):
        g = cur.copy()
        g[1:, :] |= cur[:-1, :]
        g[:-1, :] |= cur[1:, :]
        g[:, 1:] |= cur[:, :-1]
        g[:, :-1] |= cur[:, 1:]
        cur = g
    return cur


def blockify(img, cell=5, face_cell=2, face_bottom=None):
    """Quantise onto a block grid, with a finer grid for the head.

    ★★★ Measured: NPC sprites have a horizontal same-colour run length of
      p50 = 5 / p90 = 8, i.e. cloth is painted in ~5px blocks. Our sprite had
      p50 = 1 - every pixel different from its neighbour - because the source is
      a thick-paint illustration.

    But one uniform 5px grid destroys the face: at a 30px-wide head a 5px grid
    leaves 6 cells across, so eyes and mouth merge into one skin block.

    Real sprites do the same thing: broad blocks for cloth, finer clusters for
    the face. So use `face_cell` above `face_bottom` and `cell` below it.
    """
    a = np.asarray(img.convert("RGBA")).copy()
    h, w = a.shape[0], a.shape[1]
    rgb = a[:, :, :3].astype(np.int32)
    alpha = a[:, :, 3]
    out = rgb.copy()
    if face_bottom is None:
        face_bottom = 0

    def _pass(y0, y1, c):
        if y1 <= y0:
            return
        for by in range(y0, y1, c):
            for bx in range(0, w, c):
                blk = a[by:min(by + c, y1), bx:min(bx + c, w)]
                m = blk[:, :, 3] > 40
                if not m.any():
                    continue
                px = blk[m][:, :3].astype(np.int32)
                med = np.median(px, axis=0).astype(np.int32)
                yy1 = min(by + c, y1)
                xx1 = min(bx + c, w)
                out[by:yy1, bx:xx1] = med

    _pass(0, min(face_bottom, h), face_cell)
    _pass(min(face_bottom, h), h, cell)

    res = np.dstack([np.clip(out, 0, 255).astype(np.uint8),
                     alpha.astype(np.uint8)])
    return Image.fromarray(res, "RGBA")


def prune_singleton_colours(img, cell=5, min_blocks=2, face_bottom=None,
                             face_cell=2):
    """Replace colours that occupy fewer than `min_blocks` blocks with the
    nearest popular colour.

    ★ Measured: an NPC sprite on a 5x5 grid is a mosaic - its top colours own
      9%, 9%, 6%, 4% of blocks and everything else is a deliberate 1-3 block
      accent (eye white, belt stud, hair strand). Our sprite instead had
      hundreds of tones each landing on exactly one block; those singletons are
      what reads as noise/smudge.

    Blocks are re-derived with the same two-tier grid used by `blockify`, so
    the accounting matches what the eye sees.
    """
    a = np.asarray(img.convert("RGBA")).copy()
    h, w = a.shape[0], a.shape[1]
    if face_bottom is None:
        face_bottom = 0
    rgb = a[:, :, :3].astype(np.int32)
    alpha = a[:, :, 3]

    #   collect blocks
    blocks = []          # (y0, y1, x0, x1, colour)
    for (y0, y1, c) in ((0, min(face_bottom, h), face_cell),
                        (min(face_bottom, h), h, cell)):
        if y1 <= y0:
            continue
        for by in range(y0, y1, c):
            for bx in range(0, w, c):
                blk = a[by:min(by + c, y1), bx:min(bx + c, w)]
                m = blk[:, :, 3] > 40
                if m.sum() < max(2, (min(by + c, y1) - by) * (min(bx + c, w) - bx) // 4):
                    continue
                med = tuple(np.median(blk[m][:, :3], axis=0).astype(int).tolist())
                blocks.append((by, min(by + c, y1), bx, min(bx + c, w), med))

    from collections import Counter
    cnt = Counter(b[4] for b in blocks)
    popular = [col for col, n in cnt.items() if n >= min_blocks]
    if not popular:
        return img
    pop = np.array(popular, dtype=np.int32)

    out = rgb.copy()
    for (y0, y1, x0, x1, col) in blocks:
        if cnt[col] >= min_blocks:
            continue
        d = ((pop - np.array(col, np.int32)) ** 2).sum(axis=1)
        nearest = pop[int(d.argmin())]
        out[y0:y1, x0:x1] = nearest

    res = np.dstack([np.clip(out, 0, 255).astype(np.uint8),
                     alpha.astype(np.uint8)])
    return Image.fromarray(res, "RGBA")


def add_outline(img, px=1):
    #   ★ blockify BEFORE outlining, so the outline follows the block edges
    img = blockify(img, cell=5, face_cell=2, face_bottom=CHIN)
    img = prune_singleton_colours(img, cell=5, face_cell=2,
                                  face_bottom=CHIN, min_blocks=2)
    a = np.asarray(img).copy()
    m = a[:, :, 3] > 40
    ring = dilate(m, px) & ~m
    a[ring] = (INK[0], INK[1], INK[2], 255)
    a[m & (a[:, :, 3] < 255), 3] = 255
    return Image.fromarray(a, "RGBA")


_CLOTH_CACHE = {}
_CLOTH_SRC = [None]   # 由 main() 注入立绘，供 build_lower 取布料


def cloth_tile(por, w=10, h=8, colors=8):
    """从立绘的袍摆区抠一块布料，降到 w×h 并硬映射限色。

    ★ 这样袍摆和上半身是**同一支笔、同一套笔触** —— 接缝自然消失。
      立绘的袍摆区在 y350..414（腰以下），x150..280。
    """
    key = (w, h, colors)
    if key in _CLOTH_CACHE:
        return _CLOTH_CACHE[key]
    box = por.crop((150, 350, 280, 414))
    t = box.resize((w, h), Image.BOX)
    t = step_quantize(t, colors)
    a = np.asarray(t)
    _CLOTH_CACHE[key] = a
    return a


def build_lower():
    """Hem derived from the torso's own bottom rows + fold structure.

    ★ The torso is a downsampled painting and reads like cloth. The hem used to
      be a flat procedural fill - at 192x240 it is 116x42 = ~4900 px of flat
      colour, impossible to miss. Here the hem's base colours are **sampled from
      the torso's last 10 rows** and stretched, so the palette and the stroke
      density match exactly; folds and rim light are then layered on top.
    """
    HH_TOP = 38
    HH_BOT = 35
    W = HH_TOP * 2 + 8
    H = FOOT_Y - WAIST_Y
    cv = np.zeros((H, W, 4), np.uint8)
    cx = W // 2
    hem_h = HEM_Y - WAIST_Y

    #   torso row sampler
    _src = _CLOTH_SRC[0]
    _tor = build_torso(_src)
    _ta = np.asarray(_tor)
    _th, _tw = _ta.shape[0], _ta.shape[1]

    def _hw_at(y):
        u = y / float(max(1, hem_h - 1))
        base = HH_TOP + (HH_BOT - HH_TOP) * u
        if y >= hem_h - 5:
            v = (y - (hem_h - 5)) / 5.0
            base *= (1.0 - 0.36 * (v ** 1.6))
        return max(10, int(round(base)))

    _iw = max(6, int(round(HH_TOP * 0.10)))      # centre strip half-width

    for y in range(hem_h):
        hw = _hw_at(y)
        #   stretch the torso's bottom band over the hem height
        sy = _th - 1 - int(round(3.0 * y / max(1, hem_h - 1)))
        sy = max(0, min(_th - 1, sy))
        for x in range(cx - hw, cx + hw + 1):
            off = x - cx
            tx = int(round((off + hw) / float(max(1, 2 * hw)) * (_tw - 1)))
            tx = max(0, min(_tw - 1, tx))
            c = _ta[sy, tx]
            if c[3] < 40:
                c = np.array((120, 140, 175, 255), np.uint8)
            r = int(c[0]); g = int(c[1]); b = int(c[2])
            #   Darken toward the portrait's lower-half level (lum 68-85).
            #   Sampling the torso brings in the belt's bright silver, so the hem
            #   came out at lum 112 - too light and too saturated versus the
            #   torso, reading as a bright skirt under a white coat.
            r = int(r * 0.55)
            g = int(g * 0.63)
            b = int(min(255, b * 0.80))
            cv[y, x] = (r, g, b, 255)

        #   centre strip (white robe edge running down the front)
        for off in range(-_iw, _iw + 1):
            x = cx + off
            if 0 <= x < W and abs(off) <= hw - 2:
                if abs(off) >= _iw - 1:
                    c = ROBE[4]
                elif abs(off) >= _iw - 3:
                    c = ROBE[2]
                else:
                    c = ROBE[0]
                cv[y, x] = (c[0], c[1], c[2], 255)

        #   three diagonal folds radiating from the belt
        for sgn in (-1, 1):
            for k in (0.42, 0.74):
                fx = cx + sgn * int(round(hw * k)) - sgn * int(round(4.0 * y / hem_h))
                for d in (0, -1):
                    x = fx + d
                    if 0 <= x < W and abs(x - cx) > _iw + 1 and abs(x - cx) < hw - 2:
                        base = cv[y, x, :3].astype(int)
                        base = np.clip(base * 0.62, 0, 255).astype(np.uint8)
                        cv[y, x] = (base[0], base[1], base[2], 255)

        #   rim light on the silhouette edges
        for off, lift in ((-hw, 1.55), (-hw + 1, 1.20), (hw, 1.15), (hw - 1, 1.40)):
            x = cx + off
            if 0 <= x < W:
                base = cv[y, x, :3].astype(np.float32)
                base = np.clip(base * lift + 18, 0, 255).astype(np.uint8)
                cv[y, x] = (base[0], base[1], base[2], 255)

    #   contact shadow: last 2 rows
    for y in range(hem_h - 2, hem_h):
        hw = _hw_at(y)
        for x in range(cx - hw, cx + hw + 1):
            c = cv[y, x, :3].astype(np.float32)
            c = np.clip(c * 0.55, 0, 255).astype(np.uint8)
            cv[y, x] = (c[0], c[1], c[2], 255)

    #   legs + boots
    for sgn in (-1, 1):
        lx = cx + sgn * 10
        for y in range(hem_h, H - 12):
            for dx in range(-6, 7):
                cv[y, lx + dx] = (38, 44, 62, 255)
            cv[y, lx - 6] = (24, 28, 40, 255)
        for y in range(H - 12, H):
            for dx in range(-7, 8):
                cv[y, lx + dx] = LEATHER[2] + (255,)
        cv[H - 12, lx - 7:lx + 8] = LEATHER[0] + (255,)
    return Image.fromarray(cv, "RGBA")


def compose_down(por):
    frame = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    h = build_head(por)
    frame.alpha_composite(h, ((FW - h.width) // 2, HEAD_TOP))
    t = build_torso(por)
    frame.alpha_composite(t, ((FW - t.width) // 2, CHIN - 2))
    low = build_lower()
    frame.alpha_composite(low, ((FW - low.width) // 2, WAIST_Y))
    return add_outline(frame)


def compose_side(por, flip=False):
    h = build_head(por).resize((22, 38), Image.BOX)
    h = quant(h, 16)
    t = build_torso(por)
    t = quant(t.resize((40, t.height), Image.BOX), 26)
    frame = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    off = 3 if not flip else -3
    frame.alpha_composite(h, ((FW - h.width) // 2 + off, HEAD_TOP))
    frame.alpha_composite(t, ((FW - t.width) // 2 + off, CHIN - 2))
    low = build_lower()
    frame.alpha_composite(low, ((FW - low.width) // 2, WAIST_Y))
    if flip:
        frame = frame.transpose(Image.FLIP_LEFT_RIGHT)
    return add_outline(frame)


def compose_up(por):
    """背视：立绘的**头发拉宽当后脑** + 躯干左右翻转（背面 = 镜像）。

    ★ 原来用 44×64 矩形直接填满 → `add_outline` 沿矩形描边 →
      5× 下是一个**黑色矩形框**（`_sheet_preview.png` 第 4 张）。
      背面必须有形状，不能是矩形。
    """
    frame = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))

    #   后脑：取立绘头部的**发区**（左右各 20%），横向拼成后发
    head = autotrim(por.crop(CROP_HEAD))
    hw = head.width
    left_lock = head.crop((0, 0, int(hw * 0.34), head.height))
    right_lock = head.crop((int(hw * 0.66), 0, hw, head.height))
    back = Image.new("RGBA", (int(hw * 0.68), head.height), (0, 0, 0, 0))
    back.alpha_composite(left_lock, (0, 0))
    back.alpha_composite(right_lock, (right_lock.width, 0))
    #   中间用发色填满（避免露出透明）
    ba = np.asarray(back).copy()
    bm = ba[:, :, 3] > 40
    for yy in range(ba.shape[0]):
        xs = np.where(bm[yy])[0]
        if len(xs) > 1:
            for xx in range(xs[0], xs[-1] + 1):
                if ba[yy, xx, 3] < 40:
                    ba[yy, xx] = (36, 31, 29, 255)
    back = Image.fromarray(ba, "RGBA")
    back = quant(back.resize((30, 38), Image.BOX), 20)
    frame.alpha_composite(back, ((FW - 24) // 2, HEAD_TOP))

    #   躯干：立绘躯干**水平翻转**（背面 = 正面镜像，袍背与袍前的分块位置对应）
    t = build_torso(por)
    t = t.transpose(Image.FLIP_LEFT_RIGHT)
    frame.alpha_composite(t, ((FW - t.width) // 2, CHIN - 2))

    low = build_lower()
    frame.alpha_composite(low, ((FW - low.width) // 2, WAIST_Y))
    return add_outline(frame)


def bob(img, px):
    if not px:
        return img
    a = np.asarray(img).copy()
    out = np.zeros_like(a)
    if px > 0:
        out[px:] = a[:-px]
    else:
        out[:px] = a[-px:]
    return Image.fromarray(out, "RGBA")


def leg_swing(img, dx_l, dx_r):
    a = np.asarray(img).copy()
    m = a[:, :, 3] > 8
    out = a.copy()
    CX = FW // 2
    for y in range(HEM_Y, FH):
        for x in range(FW):
            if not m[y, x]:
                continue
            if x < CX - 2:
                nx = x + dx_l
            elif x > CX + 2:
                nx = x + dx_r
            else:
                continue
            if 0 <= nx < FW and out[y, nx, 3] <= 8:
                out[y, nx] = a[y, x]
    return Image.fromarray(out, "RGBA")


_WALK = ((3, -3, 0), (1, -1, 1), (-3, 3, 0), (-1, 1, 1))
_RUN = ((4, -4, -1), (2, -2, 1), (-1, 1, 2),
        (-4, 4, -1), (-2, 2, 1), (1, -1, 2))


def frame_for(base, anim, i):
    tbl = _WALK if anim == "walk" else _RUN
    dl, dr, b = tbl[i % len(tbl)]
    return bob(leg_swing(base, dl, dr), b)


def bases_of(por):
    return {
        "down": compose_down(por),
        "left": compose_side(por, False),
        "right": compose_side(por, True),
        "up": compose_up(por),
    }


def build_sheet(por, cols, anim):
    sh = Image.new("RGBA", (FW * cols, FH * ROWS), (0, 0, 0, 0))
    b = bases_of(por)
    for r, d in enumerate(DIRS):
        for c in range(cols):
            sh.alpha_composite(frame_for(b[d], anim, c), (c * FW, r * FH))
    return sh


def main():
    por = load_portrait()
    _CLOTH_SRC[0] = por
    os.makedirs(OUT_DIR, exist_ok=True)
    s = build_sheet(por, COLS, "walk")
    s.save(os.path.join(OUT_DIR, "player_shenqingya.png"))
    print("saved player_shenqingya.png", s.size)
    r = build_sheet(por, RUN_COLS, "run")
    r.save(os.path.join(OUT_DIR, "player_shenqingya_run.png"))
    print("saved player_shenqingya_run.png", r.size)

    Z = 5
    tiles = [s.crop((0, i * FH, FW, (i + 1) * FH)) for i in range(4)]
    canvas = Image.new("RGB", (FW * Z * 4 + 50, FH * Z + 20), (54, 58, 66))
    for i, f in enumerate(tiles):
        big = f.resize((FW * Z, FH * Z), Image.NEAREST)
        bg = Image.new("RGBA", big.size, (120, 128, 142, 255))
        bg.alpha_composite(big)
        canvas.paste(bg.convert("RGB"), (10 + i * (FW * Z + 10), 10))
    p = os.path.join(APP, "_sheet_preview.png")
    canvas.save(p)
    print("saved", p, canvas.size)


if __name__ == "__main__":
    main()
