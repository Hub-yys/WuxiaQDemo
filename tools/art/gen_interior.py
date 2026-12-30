# -*- coding: utf-8 -*-
"""生成客栈 / 药庐的室内素材（手绘风：4x 超采样 + LANCZOS + 深棕描边）。

输出到 godot/assets/deco/：
    floor_wood.png    128x128  无缝木地板（world_ground 会把它当底纹整图平铺）
    counter.png       192x112  客栈柜台
    table_low.png     128x96   矮桌
    stool.png          64x64   木凳
    shelf_herb.png    160x192  药柜（多抽屉 + 抽屉环）
    jar_herb.png       64x64   药罐（三只）
用法：python gen_interior.py
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw

APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(APP, "godot", "assets", "deco")

SS = 4                      # 超采样
INK = (58, 42, 34, 255)     # #3A2A22 深棕描边
WOOD = (185, 138, 90)
WOOD_D = (138, 96, 58)
WOOD_DD = (104, 70, 42)
WOOD_HI = (216, 177, 131)
CREAM = (246, 239, 224)
CREAM_D = (226, 214, 190)


def _canvas(w, h):
    return Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))


def _down(img, w, h):
    return img.resize((w, h), Image.LANCZOS)


def _outline(img, color=INK, width=1):
    """给不透明区域外扩一圈描边（像素画/手绘通用做法）。"""
    a = np.array(img)
    op = a[:, :, 3] > 8
    h, w = op.shape
    edge = np.zeros_like(op)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        sh = np.zeros_like(op)
        xs = slice(max(0, dx), w + min(0, dx))
        ys = slice(max(0, dy), h + min(0, dy))
        xd = slice(max(0, -dx), w + min(0, -dx))
        yd = slice(max(0, -dy), h + min(0, -dy))
        sh[ys, xs] = op[yd, xd]
        edge |= sh
    edge &= ~op
    if width > 1:
        for _ in range(width - 1):
            op2 = op | edge
            edge2 = np.zeros_like(op2)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                sh = np.zeros_like(op2)
                xs = slice(max(0, dx), w + min(0, dx))
                ys = slice(max(0, dy), h + min(0, dy))
                xd = slice(max(0, -dx), w + min(0, -dx))
                yd = slice(max(0, -dy), h + min(0, -dy))
                sh[ys, xs] = op2[yd, xd]
                edge2 |= sh
            edge |= edge2 & ~op2
    a[edge] = color
    return Image.fromarray(a, "RGBA")


def floor_wood():
    """无缝木地板：横向长条 + 错缝 + 木纹 + 接缝。"""
    S = 128
    img = Image.new("RGB", (S, S), WOOD)
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(7)
    rows = 4                      # 每条 32px
    hh = S // rows
    for r in range(rows):
        y = r * hh
        # 板面分档明暗
        base = rng.uniform(-0.06, 0.06)
        col = tuple(int(max(0, min(255, c * (1 + base)))) for c in WOOD)
        d.rectangle([0, y, S - 1, y + hh - 1], fill=col)
        # 错缝接缝（竖向）
        joint = int((r * 47 + 19) % S)
        for jx in (joint, (joint + 64) % S):
            d.line([(jx, y), (jx, y + hh - 1)], fill=(96, 64, 40), width=1)
        # 木纹：2~3 条浅色/深色横向细线
        for _ in range(3):
            gy = y + int(rng.integers(4, hh - 4))
            gx0 = int(rng.integers(0, S - 30))
            glen = int(rng.integers(18, 60))
            gc = WOOD_HI if rng.random() < 0.5 else (150, 105, 64)
            d.line([(gx0, gy), (min(S - 1, gx0 + glen), gy + int(rng.integers(-1, 2)))],
                   fill=gc, width=1)
        # 上下接缝
        d.line([(0, y), (S, y)], fill=(92, 62, 38), width=1)
    # 四周细微暗角（避免平铺完全无变化）
    px = img.load()
    for yy in range(S):
        for xx in range(S):
            if (xx + yy) % 37 == 0:
                r, g, b = px[xx, yy]
                px[xx, yy] = (max(0, r - 6), max(0, g - 5), max(0, b - 4))
    return img.convert("RGBA")


def counter():
    W, H = 192, 112
    img = _canvas(W, H)
    d = ImageDraw.Draw(img)

    def r(x0, y0, x1, y1, c):
        d.rectangle([x0 * SS, y0 * SS, x1 * SS, y1 * SS], fill=c)

    # 台面（略宽出柜体）
    r(4, 20, W - 4, 36, WOOD_D)
    r(4, 20, W - 4, 22, WOOD_HI)
    r(2, 34, W - 2, 42, WOOD)          # 前沿板
    # 柜体
    r(8, 42, W - 8, H - 6, WOOD)
    # 柜门格
    for i in range(4):
        x0 = 12 + i * 44
        r(x0, 50, x0 + 36, H - 12, (172, 124, 78))
        r(x0 + 2, 52, x0 + 34, 56, WOOD_HI)
        r(x0 + 2, H - 16, x0 + 34, H - 14, WOOD_DD)
        # 门环
        d.ellipse([(x0 + 16) * SS, (66) * SS, (x0 + 22) * SS, (72) * SS],
                  fill=(214, 190, 132), outline=INK, width=1 * SS)
    # 底部裙线
    r(8, H - 8, W - 8, H - 5, WOOD_DD)
    img = _down(img, W, H)
    return _outline(img)


def table_low():
    W, H = 128, 96
    img = _canvas(W, H)
    d = ImageDraw.Draw(img)

    def r(x0, y0, x1, y1, c):
        d.rectangle([x0 * SS, y0 * SS, x1 * SS, y1 * SS], fill=c)

    # 桌面
    r(10, 18, W - 10, 34, WOOD)
    r(10, 18, W - 10, 21, WOOD_HI)
    r(14, 32, W - 14, 36, WOOD_D)
    # 四条腿（透视：后腿短、前腿长）
    for x0, top, bot in ((22, 34, 66), (98, 34, 66), (16, 34, 84), (104, 34, 84)):
        r(x0, top, x0 + 8, bot, WOOD_D)
        r(x0 + 2, top, x0 + 4, bot, WOOD_HI)
    # 横撑
    r(26, 74, 96, 78, WOOD_DD)
    img = _down(img, W, H)
    return _outline(img)


def stool():
    W, H = 64, 64
    img = _canvas(W, H)
    d = ImageDraw.Draw(img)

    def r(x0, y0, x1, y1, c):
        d.rectangle([x0 * SS, y0 * SS, x1 * SS, y1 * SS], fill=c)

    r(10, 22, 54, 32, WOOD)
    r(10, 22, 54, 24, WOOD_HI)
    for x0 in (14, 44):
        r(x0, 32, x0 + 6, 58, WOOD_D)
    r(14, 44, 50, 47, WOOD_DD)
    img = _down(img, W, H)
    return _outline(img)


def shelf_herb():
    W, H = 160, 192
    img = _canvas(W, H)
    d = ImageDraw.Draw(img)

    def r(x0, y0, x1, y1, c):
        d.rectangle([x0 * SS, y0 * SS, x1 * SS, y1 * SS], fill=c)

    # 顶部檐口
    r(4, 6, W - 4, 18, WOOD_D)
    r(2, 16, W - 2, 22, WOOD)
    # 柜体
    r(8, 22, W - 8, H - 8, (150, 104, 64))
    # 抽屉阵列 4x5
    cols, rows = 4, 5
    for cx in range(cols):
        for cy in range(rows):
            x0 = 14 + cx * 34
            y0 = 28 + cy * 31
            r(x0, y0, x0 + 28, y0 + 25, (180, 132, 84))
            r(x0 + 1, y0 + 1, x0 + 27, y0 + 3, WOOD_HI)
            r(x0 + 1, y0 + 22, x0 + 27, y0 + 24, WOOD_DD)
            # 抽屉环
            d.ellipse([(x0 + 11) * SS, (y0 + 9) * SS, (x0 + 17) * SS, (y0 + 15) * SS],
                      fill=(214, 190, 132), outline=INK, width=1 * SS)
    # 柜脚
    r(10, H - 8, 24, H - 2, WOOD_DD)
    r(W - 24, H - 8, W - 10, H - 2, WOOD_DD)
    img = _down(img, W, H)
    return _outline(img)


def jar_herb():
    W, H = 64, 64
    img = _canvas(W, H)
    d = ImageDraw.Draw(img)

    def jar(cx, top, w, h, body, lid):
        x0, x1 = cx - w // 2, cx + w // 2
        d.ellipse([x0 * SS, top * SS, x1 * SS, (top + w) * SS], fill=lid, outline=INK, width=1 * SS)
        d.rounded_rectangle([x0 * SS, (top + w // 3) * SS, x1 * SS, (top + h) * SS],
                            radius=6 * SS, fill=body, outline=INK, width=1 * SS)
        d.rectangle([(x0 + 4) * SS, (top + h // 2) * SS, (x1 - 4) * SS, (top + h // 2 + 8) * SS],
                    fill=CREAM_D)
        d.text((cx - 6, top + h // 2), "药", fill=(90, 60, 40)) if False else None

    jar(20, 12, 24, 46, (196, 202, 196), (120, 128, 122))
    jar(44, 20, 20, 38, (214, 190, 152), (150, 112, 70))
    jar(32, 4, 16, 30, (188, 120, 96), (120, 70, 54))
    img = _down(img, W, H)
    return _outline(img)


def main():
    os.makedirs(OUT, exist_ok=True)
    jobs = {
        "floor_wood": floor_wood(),
        "counter": counter(),
        "table_low": table_low(),
        "stool": stool(),
        "shelf_herb": shelf_herb(),
        "jar_herb": jar_herb(),
    }
    for name, im in jobs.items():
        p = os.path.join(OUT, name + ".png")
        im.save(p)
        print("saved", p, im.size)


if __name__ == "__main__":
    main()
