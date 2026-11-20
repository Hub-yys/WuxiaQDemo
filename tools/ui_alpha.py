# -*- coding: utf-8 -*-
"""打印单张 UI 素材的边框/内部 alpha 与颜色统计，用于决定九宫格边距。

运行：
  python tools/ui_alpha.py jh_panel_global.png jh_panel_hud_quest.png ...
"""
import os
import sys
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI = os.path.join(ROOT, "godot", "assets", "ui")


def strip_alpha(im, box):
    """返回 box 区域的平均 alpha（0~255）。"""
    crop = im.crop(box)
    a = crop.getchannel("A")
    px = list(a.getdata())
    if not px:
        return 0.0
    return sum(px) / len(px)


def report(name):
    p = os.path.join(UI, name)
    if not os.path.exists(p):
        print("MISSING:", name)
        return
    im = Image.open(p).convert("RGBA")
    w, h = im.size
    print("\n=== %s  %dx%d ===" % (name, w, h))

    # 每条边的前 N 像素平均 alpha，找出「边框宽度」
    for edge, n in (("left", min(40, w // 2)), ("right", min(40, w // 2)),
                    ("top", min(40, h // 2)), ("bottom", min(40, h // 2))):
        vals = []
        for i in range(n):
            if edge == "left":
                vals.append(strip_alpha(im, (i, 0, i + 1, h)))
            elif edge == "right":
                vals.append(strip_alpha(im, (w - 1 - i, 0, w - i, h)))
            elif edge == "top":
                vals.append(strip_alpha(im, (0, i, w, i + 1)))
            else:
                vals.append(strip_alpha(im, (0, h - 1 - i, w, h - i)))
        s = " ".join("%.0f" % v for v in vals[:20])
        print("  %-6s %s" % (edge, s))

    # 中心区域：颜色 + alpha 是否均匀
    cx0, cy0 = w // 2 - 2, h // 2 - 2
    print("  center rgba =", im.getpixel((cx0, cy0)))
    # 中心 1/3 区域的颜色方差，判断能否安全拉伸
    box = (w // 3, h // 3, w * 2 // 3, h * 2 // 3)
    crop = im.crop(box)
    cols = crop.getcolors(maxcolors=100000)
    if cols:
        cols.sort(reverse=True)
        tot = sum(c for c, _ in cols)
        top = cols[0]
        print("  center dominant %s = %.1f%%  (distinct=%d)" %
              (top[1], 100.0 * top[0] / tot, len(cols)))


for nm in sys.argv[1:]:
    report(nm)
