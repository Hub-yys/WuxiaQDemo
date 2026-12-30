#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 AI 生成的「白底建筑图」处理成游戏用的透明底贴图。

用法:
    python cutout_building.py <in.png> <out.png> <目标宽度> [容差]

步骤:
    1. 抹掉右下角的 "AI生成" 水印（那一片永远在建筑之外）
    2. 取四角中位色作为背景色；与背景色每通道相差不超过容差的像素算候选
       （模型画的白底不是纯白，而是 246/245/243 这种带色温的灰白，
        用固定亮度阈值会把白墙一起吃掉）
    3. 只把「连到图像边界」的候选像素判为背景 —— 建筑内部的浅色墙面、
       石阶、墙面污渍全部保留，不会被抠出洞
    4. 边缘收 1px + 轻微羽化，去掉白边光晕
    5. 裁到内容外框，再按目标宽度等比缩小（LANCZOS）
"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def _border_connected(cand):
    """返回 cand 中与图像四边连通的像素（布尔数组）。"""
    bg = np.zeros_like(cand)
    bg[0, :] = cand[0, :]
    bg[-1, :] = cand[-1, :]
    bg[:, 0] = cand[:, 0]
    bg[:, -1] = cand[:, -1]
    while True:
        nb = bg.copy()
        nb[1:, :] |= bg[:-1, :]
        nb[:-1, :] |= bg[1:, :]
        nb[:, 1:] |= bg[:, :-1]
        nb[:, :-1] |= bg[:, 1:]
        nb &= cand
        if np.array_equal(nb, bg):
            return bg
        bg = nb


def cutout(src_path, out_path, target_w, tol=9, enclosed=True, white=True,
           target_h=0, enc_tol=5, white_min=195):
    im = Image.open(src_path).convert("RGB")
    W, H = im.size

    # ---- 1) 水印：右下角一条，抹成背景色 ----
    a = np.asarray(im).astype(np.int16)
    corners = np.concatenate([
        a[:12, :12].reshape(-1, 3), a[:12, -12:].reshape(-1, 3),
        a[-12:, :12].reshape(-1, 3),
    ])
    bg_col = np.median(corners, axis=0)
    ImageDraw.Draw(im).rectangle([W - 210, H - 48, W, H],
                                 fill=tuple(int(v) for v in bg_col))
    a = np.asarray(im).astype(np.int16)

    # ---- 2) 背景候选 ----
    # 两条并集：
    #   a) 与背景色几乎一致 —— 纯底色
    #   b) 很亮且几乎无饱和度 —— 模型在地面上画的那圈浅灰投影
    # 白墙要保住：实测抹灰墙 sat≈0.06~0.10，底色/投影 sat<0.03，
    # 所以饱和度阈值卡在 0.05（早期用 0.10 会把白墙一起吃掉）。
    # --no-white：主体本身是白色（白花）时关掉 b)，否则花瓣会被抠掉。
    mn = a.min(axis=2)
    mx = a.max(axis=2)
    sat = (mx - mn) / np.maximum(mx, 1)
    near_bg = np.abs(a - bg_col).max(axis=2) <= tol
    cand = near_bg
    if white:
        cand = cand | ((mn > white_min) & (sat < 0.05))

    # ---- 3) 只删连到边界的 ----
    bg = _border_connected(cand)

    # 敞棚/门洞这类「被柱子围住的白底」不连边界，但颜色就是纯底色，
    # 必须也抠掉，否则棚子中间会留一块白板。容差收紧到 5，
    # 白墙（与底色差 9 左右）不会被误伤。
    # 例外：窗棂背后那层浅色衬底同样接近底色，硬抠会把窗户挖穿，
    # 这类图用 --no-enclosed 关掉。
    if enclosed:
        bg |= np.abs(a - bg_col).max(axis=2) <= enc_tol
    alpha = Image.fromarray(np.where(bg, 0, 255).astype(np.uint8), "L")

    # ---- 4) 收边 + 羽化 ----
    alpha = alpha.filter(ImageFilter.MinFilter(3))
    alpha = alpha.filter(ImageFilter.GaussianBlur(0.6))

    rgba = im.convert("RGBA")
    rgba.putalpha(alpha)

    # ---- 5) 裁到内容外框再缩放 ----
    bbox = rgba.getbbox()
    if bbox is None:
        raise SystemExit("抠图结果为空，检查白底阈值")
    rgba = rgba.crop(bbox)

    w, h = rgba.size
    if target_h > 0:
        rgba = rgba.resize((target_w, target_h), Image.LANCZOS)
        nh = target_h
    else:
        nh = max(1, int(round(h * target_w / float(w))))
        rgba = rgba.resize((target_w, nh), Image.LANCZOS)
    rgba.save(out_path)
    print("OK %s  %dx%d -> %dx%d" % (out_path, w, h, target_w, nh))
    return rgba.size


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("width", type=int)
    ap.add_argument("--height", type=int, default=0)
    ap.add_argument("--tol", type=int, default=9)
    ap.add_argument("--enc-tol", type=int, default=5)
    ap.add_argument("--white-min", type=int, default=195)
    ap.add_argument("--no-enclosed", action="store_true")
    ap.add_argument("--no-white", action="store_true")
    a = ap.parse_args()
    cutout(a.src, a.dst, a.width, a.tol, not a.no_enclosed, not a.no_white,
           a.height, a.enc_tol, a.white_min)
