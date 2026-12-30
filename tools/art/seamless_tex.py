#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把一张 AI 生成的地面材质图处理成可无缝平铺的游戏地面贴图。

用法:
    python seamless_tex.py <in.png> <out.png> <尺寸> [--sat 1.0] [--bright 1.0]
                           [--warm 0.0] [--ramp 0.25]

做法（offset + 边缘混合）:
    out = 原图 * mask + (原图平移半张) * (1 - mask)
    mask 在图片中心为 1、靠近四条边时平滑降到 0。
    于是 out 的四条边全部取自「平移图的边」= 原图的中心区域，
    左右边、上下边在原图里本来就是相邻的 → 平铺无缝。

副作用: 位于原图角落的内容（包括 AI 水印）会被平移图顶掉，等于免费去水印。
"""
import argparse

import numpy as np
from PIL import Image


def make_seamless(arr, ramp_frac):
    h, w = arr.shape[:2]
    shifted = np.roll(arr, (h // 2, w // 2), axis=(0, 1))
    ramp = max(2.0, w * ramp_frac)
    xs = np.arange(w, dtype=np.float32)
    ys = np.arange(h, dtype=np.float32)
    dx = np.minimum(xs, w - 1 - xs)
    dy = np.minimum(ys, h - 1 - ys)
    mx = np.clip(dx / ramp, 0.0, 1.0)
    my = np.clip(dy / ramp, 0.0, 1.0)
    mx = mx * mx * (3.0 - 2.0 * mx)
    my = my * my * (3.0 - 2.0 * my)
    mask = np.minimum(mx[None, :], my[:, None])[:, :, None]
    out = arr.astype(np.float32) * mask + shifted.astype(np.float32) * (1.0 - mask)
    return np.clip(out, 0, 255).astype(np.uint8)


def adjust(arr, sat=1.0, bright=1.0, warm=0.0, gamma=1.0, gain=(1.0, 1.0, 1.0)):
    a = arr.astype(np.float32)
    if gamma != 1.0:
        a = 255.0 * np.power(a / 255.0, gamma)
    a *= np.array(gain, dtype=np.float32)[None, None, :]
    if sat != 1.0:
        lum = (a * np.array([0.299, 0.587, 0.114], dtype=np.float32)).sum(axis=2, keepdims=True)
        a = lum + (a - lum) * sat
    if bright != 1.0:
        a *= bright
    if warm != 0.0:
        a[:, :, 0] += 255.0 * warm
        a[:, :, 2] -= 255.0 * warm
    return np.clip(a, 0, 255).astype(np.uint8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("size", type=int)
    ap.add_argument("--sat", type=float, default=1.0)
    ap.add_argument("--bright", type=float, default=1.0)
    ap.add_argument("--warm", type=float, default=0.0)
    ap.add_argument("--gamma", type=float, default=1.0)
    ap.add_argument("--gain", default="1,1,1")
    ap.add_argument("--ramp", type=float, default=0.25)
    args = ap.parse_args()

    gain = tuple(float(v) for v in args.gain.split(","))
    im = Image.open(args.src).convert("RGB").resize((args.size, args.size), Image.LANCZOS)
    arr = np.asarray(im)
    arr = adjust(arr, args.sat, args.bright, args.warm, args.gamma, gain)
    arr = make_seamless(arr, args.ramp)
    rgba = np.dstack([arr, np.full(arr.shape[:2], 255, dtype=np.uint8)])
    Image.fromarray(rgba, "RGBA").save(args.dst)
    print("[TEX] %s -> %s (%dx%d)" % (args.src, args.dst, args.size, args.size))


if __name__ == "__main__":
    main()
