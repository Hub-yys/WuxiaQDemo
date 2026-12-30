# -*- coding: utf-8 -*-
"""第二组室内素材：村长家 / 铁匠铺（含房间底图）。

复用 gen_interior.py 的画布/描边/配色；只新增文件，不覆盖已有素材。
用法：python gen_interior2.py
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from gen_interior import (SS, INK, WOOD, WOOD_D, WOOD_DD, WOOD_HI, CREAM,  # noqa: E402
                          _canvas, _down, _outline)

APP = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(APP, "godot", "assets", "deco")


def anvil():
    W, H = 96, 64
    img = _canvas(W, H)
    d = ImageDraw.Draw(img)

    def r(x0, y0, x1, y1, c):
        d.rectangle([x0 * SS, y0 * SS, x1 * SS, y1 * SS], fill=c)

    # 木墩
    r(24, 34, 72, 60, WOOD_D)
    r(24, 34, 72, 38, WOOD)
    for x in range(28, 70, 8):
        r(x, 38, x + 2, 58, WOOD_DD)
    # 铁砧：底座 + 台面 + 尖角
    r(30, 26, 66, 34, (92, 96, 104))
    r(26, 18, 70, 28, (120, 126, 136))
    r(26, 18, 70, 20, (168, 176, 188))
    # 尖角（左右各一）
    d.polygon([(26 * SS, 19 * SS), (10 * SS, 22 * SS), (26 * SS, 25 * SS)],
              fill=(120, 126, 136), outline=INK, width=1 * SS)
    d.polygon([(70 * SS, 19 * SS), (86 * SS, 22 * SS), (70 * SS, 25 * SS)],
              fill=(120, 126, 136), outline=INK, width=1 * SS)
    img = _down(img, W, H)
    return _outline(img)


def forge():
    W, H = 176, 128
    img = _canvas(W, H)
    d = ImageDraw.Draw(img)

    def r(x0, y0, x1, y1, c):
        d.rectangle([x0 * SS, y0 * SS, x1 * SS, y1 * SS], fill=c)

    # 石砌炉体
    r(12, 24, W - 12, H - 10, (108, 104, 98))
    for yy in range(24, H - 10, 18):
        off = 0 if (yy // 18) % 2 == 0 else 14
        for xx in range(12 + off, W - 12, 28):
            r(xx, yy, min(W - 12, xx + 25), min(H - 10, yy + 15), (124, 119, 112))
            d.line([(xx * SS, yy * SS), (min(W - 12, xx + 25) * SS, yy * SS)],
                   fill=(70, 66, 62), width=1 * SS)
    # 炉口 + 火光
    r(52, 58, 124, 112, (26, 18, 14))
    d.ellipse([60 * SS, 66 * SS, 116 * SS, 104 * SS], fill=(52, 26, 12))
    d.ellipse([70 * SS, 74 * SS, 106 * SS, 98 * SS], fill=(150, 66, 22))
    d.ellipse([78 * SS, 80 * SS, 98 * SS, 94 * SS], fill=(238, 150, 52))
    d.ellipse([84 * SS, 84 * SS, 92 * SS, 91 * SS], fill=(255, 224, 140))
    # 炉顶排烟口
    r(72, 8, 104, 26, (92, 88, 84))
    r(76, 12, 100, 22, (30, 24, 20))
    # 底部炭堆
    r(30, H - 14, W - 30, H - 8, (40, 30, 26))
    for i in range(10):
        x = 36 + i * 10
        r(x, H - 16 + (i % 2) * 2, x + 4, H - 12 + (i % 2) * 2, (196, 92, 34))
    img = _down(img, W, H)
    return _outline(img)


def rack():
    W, H = 160, 96
    img = _canvas(W, H)
    d = ImageDraw.Draw(img)

    def r(x0, y0, x1, y1, c):
        d.rectangle([x0 * SS, y0 * SS, x1 * SS, y1 * SS], fill=c)

    # 立柱 + 横梁
    r(10, 10, 18, 88, WOOD_D)
    r(W - 18, 10, W - 10, 88, WOOD_D)
    r(10, 20, W - 10, 28, WOOD)
    # 挂着的剑（斜向，简化）+ 枪
    d.polygon([(30 * SS, 30 * SS), (40 * SS, 30 * SS), (78 * SS, 74 * SS), (70 * SS, 80 * SS)],
              fill=(190, 196, 206), outline=INK, width=1 * SS)
    r(34, 26, 44, 34, WOOD_DD)            # 剑格
    r(84, 14, 90, 82, WOOD_D)             # 枪杆
    d.polygon([(84 * SS, 14 * SS), (90 * SS, 14 * SS), (87 * SS, 2 * SS)],
              fill=(198, 204, 214), outline=INK, width=1 * SS)
    # 第二把剑
    d.polygon([(104 * SS, 30 * SS), (112 * SS, 30 * SS), (138 * SS, 72 * SS), (130 * SS, 78 * SS)],
              fill=(170, 176, 188), outline=INK, width=1 * SS)
    r(106, 26, 116, 34, WOOD_DD)
    img = _down(img, W, H)
    return _outline(img)


def shelf_book():
    W, H = 128, 176
    img = _canvas(W, H)
    d = ImageDraw.Draw(img)

    def r(x0, y0, x1, y1, c):
        d.rectangle([x0 * SS, y0 * SS, x1 * SS, y1 * SS], fill=c)

    # 柜体
    r(8, 12, W - 8, H - 8, (150, 104, 64))
    r(4, 6, W - 4, 14, WOOD_D)
    r(8, H - 10, W - 8, H - 4, WOOD_DD)
    # 4 层隔板
    colors = [(150, 70, 58), (86, 122, 96), (78, 100, 134), (170, 140, 70)]
    for s in range(4):
        y0 = 20 + s * 36
        r(12, y0 + 30, W - 12, y0 + 34, WOOD_DD)
        x = 16
        i = 0
        while x < W - 22:
            bw = 8 + (i * 5 + s * 3) % 7
            bh = 20 + (i * 3 + s) % 8
            c = colors[(i + s) % 4]
            r(x, y0 + 30 - bh, x + bw, y0 + 30, c)
            r(x, y0 + 30 - bh, x + 2, y0 + 30, tuple(min(255, int(v * 1.25)) for v in c))
            x += bw + 3
            i += 1
    # 卷轴（顶层右侧）
    r(84, 22, 92, 48, (214, 190, 152))
    r(94, 26, 102, 48, (200, 174, 132))
    img = _down(img, W, H)
    return _outline(img)


# ---------------------------------------------------------------- 房间底图
def room(seed, windows, accent):
    W, H = 1536, 896
    WALL, BORDER, DOOR_W = 176, 12, 128
    rng = np.random.default_rng(seed)
    PLASTER, PLASTER_D = (238, 230, 212), (210, 200, 178)
    img = Image.new("RGB", (W, H), WOOD)
    d = ImageDraw.Draw(img)

    y = WALL
    while y < H:
        h = min(48, H - y)
        joint = int(rng.integers(0, 256))
        x = -joint
        while x < W:
            plen = int(rng.integers(140, 320))
            x0, x1 = max(0, x), min(W, x + plen)
            if x1 > x0:
                j = float(rng.uniform(-0.07, 0.07))
                c = tuple(int(max(0, min(255, v * (1 + j)))) for v in WOOD)
                d.rectangle([x0, y, x1 - 1, y + h - 1], fill=c)
                for _ in range(2):
                    gy = y + int(rng.integers(6, h - 6))
                    gx0 = int(rng.integers(x0, x1 - 20)) if x1 - x0 > 24 else x0 + 2
                    glen = int(rng.integers(20, min(90, max(24, x1 - gx0))))
                    gc = WOOD_HI if rng.random() < 0.45 else (146, 102, 62)
                    d.line([(gx0, gy), (gx0 + glen, gy)], fill=gc, width=1)
                d.line([(x1 - 1, y), (x1 - 1, y + h - 1)], fill=(92, 62, 38), width=1)
            x += plen
        d.line([(0, y), (W, y)], fill=(92, 62, 38), width=1)
        y += h

    # 顶墙
    d.rectangle([0, 0, W, 118], fill=PLASTER)
    for yy in range(0, 118, 7):
        for xx in range(int(rng.integers(0, 64)), W, 37):
            if rng.random() < 0.5:
                d.point((xx, yy), fill=PLASTER_D)
    d.rectangle([0, 116, W, 122], fill=INK)
    d.rectangle([0, 122, W, WALL], fill=WOOD_D)
    for xx in range(0, W, 96):
        d.line([(xx, 122), (xx, WALL - 1)], fill=(120, 82, 50), width=1)
    d.rectangle([0, WALL - 4, W, WALL - 1], fill=INK)

    for cx in windows:
        ww, wh = 96, 66
        x0, y0 = cx - ww // 2, 24
        d.rectangle([x0 - 4, y0 - 4, x0 + ww + 3, y0 + wh + 3], fill=INK)
        d.rectangle([x0, y0, x0 + ww - 1, y0 + wh - 1], fill=(244, 238, 220))
        for gx in range(x0 + 12, x0 + ww, 18):
            d.line([(gx, y0 + 2), (gx, y0 + wh - 3)], fill=(196, 176, 140), width=1)
        for gy in range(y0 + 12, y0 + wh, 18):
            d.line([(x0 + 2, gy), (x0 + ww - 3, gy)], fill=(196, 176, 140), width=1)

    # 边框 + 门洞
    d.rectangle([0, 0, BORDER, H], fill=WOOD_DD)
    d.rectangle([W - BORDER, 0, W, H], fill=WOOD_DD)
    d.rectangle([0, H - BORDER, W, H], fill=WOOD_DD)
    dk = (W - DOOR_W) // 2
    d.rectangle([dk, H - BORDER, dk + DOOR_W, H], fill=WOOD)
    d.rectangle([dk - 6, H - 46, dk + DOOR_W + 6, H - BORDER], fill=(96, 66, 44))
    d.rectangle([dk + 16, H - 96, dk + DOOR_W - 16, H - 52], fill=(122, 86, 58))
    d.rectangle([dk + 20, H - 92, dk + DOOR_W - 20, H - 56], fill=(150, 110, 76))

    # 家居点缀
    if accent == "home":
        d.rectangle([588, 470, 948, 710], fill=(116, 62, 50))
        d.rectangle([600, 482, 936, 698], fill=(150, 84, 64))
        d.rectangle([612, 494, 924, 686], fill=(128, 68, 54))
        for gx in range(624, 924, 24):
            d.line([(gx, 494), (gx, 686)], fill=(112, 58, 46), width=1)
    elif accent == "smith":
        for i in range(5):
            ex = int(rng.integers(980, 1400))
            ey = int(rng.integers(230, 430))
            ew = int(rng.integers(40, 90))
            eh = int(rng.integers(16, 30))
            d.ellipse([ex, ey, ex + ew, ey + eh], fill=(74, 60, 48))
        for _ in range(60):
            sx = int(rng.integers(950, 1450))
            sy = int(rng.integers(220, 520))
            d.point((sx, sy), fill=(58, 48, 40))

    # 明暗
    a = np.asarray(img).astype(np.int16)
    yy = np.arange(H)[:, None]
    xx = np.arange(W)[None, :]
    shadow = np.zeros((H, W))
    shadow += np.clip((yy - WALL) / 60.0, 0, 1) * (yy >= WALL) * -38
    shadow += np.clip((WALL - yy) / 40.0, 0, 1) * (yy < WALL) * -18
    shadow -= np.clip((BORDER + 18 - xx) / 18.0, 0, 1) * 26
    shadow -= np.clip((xx - (W - BORDER - 18)) / 18.0, 0, 1) * 26
    shadow -= np.clip((yy - (H - BORDER - 18)) / 18.0, 0, 1) * 26
    a = np.clip(a + shadow[:, :, None], 0, 255).astype(np.uint8)
    return Image.fromarray(a, "RGB")


def main():
    os.makedirs(OUT, exist_ok=True)
    jobs = {
        "anvil": anvil(),
        "forge": forge(),
        "rack": rack(),
        "shelf_book": shelf_book(),
        "floor_liubo": room(31, [560, 980], "home"),
        "floor_smith": room(43, [700], "smith"),
    }
    for name, im in jobs.items():
        p = os.path.join(OUT, name + ".png")
        im.save(p)
        print("saved", p, im.size)


if __name__ == "__main__":
    main()
