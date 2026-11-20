# -*- coding: utf-8 -*-
"""章节结束卡素材预览：白色云纹底 + 金边标题条 + 花纹线。

运行：
  python tools/ui_chapter_preview.py
输出：
  out_tex/ui_chapter_preview.png
"""
import os
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI = os.path.join(ROOT, "godot", "assets", "ui")
OUT = os.path.join(ROOT, "out_tex", "ui_chapter_preview.png")

W, H = 1280, 720
canvas = Image.new("RGBA", (W, H), (8, 8, 10, 255))


def paste(name, xy, scale=1.0, box=None):
    p = os.path.join(UI, name)
    if not os.path.exists(p):
        print("MISSING:", name)
        return None
    im = Image.open(p).convert("RGBA")
    if box is not None:
        im = im.resize(box, Image.LANCZOS)
    elif scale != 1.0:
        im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
    canvas.alpha_composite(im, (int(xy[0]), int(xy[1])))
    print("%-30s %dx%d @ %s" % (name, im.width, im.height, xy))
    return im


# 云纹底（全屏压暗铺）
paste("jh_panel_main.png", (-140, -80), box=(1560, 880))

# 主标题条：拉宽
paste("jh_panel_title_bar.png", (400, 232), box=(480, 64))
paste("jh_panel_title_bar.png", (330, 470), box=(620, 44))

# 花纹线
if os.path.exists(os.path.join(UI, "jh_ornament_v.png")):
    orn = Image.open(os.path.join(UI, "jh_ornament_v.png")).convert("RGBA")
    orn = orn.resize((8, 560), Image.LANCZOS).rotate(-90, expand=True)
    canvas.alpha_composite(orn, (360, 316))

# 结果横幅
paste("jh_result_win.png", (140, 552), box=(1000, 126))

d = ImageDraw.Draw(canvas)
d.text((470, 250), "CHAPTER TITLE AREA", fill=(200, 190, 150, 200))
d.text((420, 486), "SUBTITLE AREA", fill=(200, 190, 150, 200))

canvas.save(OUT)
print("saved:", OUT, canvas.size)
