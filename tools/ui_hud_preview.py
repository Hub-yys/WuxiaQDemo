# -*- coding: utf-8 -*-
"""HUD 素材合成预览：把 HUD 相关素材摆到一张深色底图上，肉眼看搭配。

运行：
  python tools/ui_hud_preview.py
输出：
  out_tex/ui_hud_preview.png
"""
import os
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI = os.path.join(ROOT, "godot", "assets", "ui")
OUT = os.path.join(ROOT, "out_tex", "ui_hud_preview.png")

W, H = 1400, 900
canvas = Image.new("RGBA", (W, H), (26, 24, 22, 255))


def paste(name, xy, scale=1.0):
    p = os.path.join(UI, name)
    if not os.path.exists(p):
        print("MISSING:", name)
        return None
    im = Image.open(p).convert("RGBA")
    if scale != 1.0:
        im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
    canvas.alpha_composite(im, (int(xy[0]), int(xy[1])))
    print("%-28s %dx%d @ %s scale=%.2f" % (name, im.width, im.height, xy, scale))
    return im


# ---- 底：全局面板九宫格拉伸（这里直接铺一块示意） ----
g = Image.open(os.path.join(UI, "jh_panel_global.png")).convert("RGBA")
bg = g.resize((320, 170), Image.LANCZOS)
canvas.alpha_composite(bg, (20, 20))
canvas.text if False else None

# 边框提示线
from PIL import ImageDraw
d = ImageDraw.Draw(canvas)
d.rectangle([20, 20, 340, 190], outline=(120, 100, 50, 255))

# ---- 头像框 ----
paste("jh_portrait_frame.png", (16, 8), 0.55)

# ---- 血/气/真 条 ----
paste("jh_bar_bg.png", (60, 60), 1.0)
paste("jh_bar_hp.png", (60, 60), 1.0)
paste("jh_bar_bg.png", (60, 86), 1.0)
paste("jh_bar_mp.png", (60, 86), 1.0)
paste("jh_bar_gauge_bg.png", (60, 112), 1.0)
paste("jh_bar_gauge.png", (60, 112), 1.0)

# ---- 任务追踪框 ----
paste("jh_panel_hud_quest.png", (380, 20), 1.0)
paste("jh_icon_quest.png", (400, 40), 0.5)

# ---- 标题条 ----
paste("jh_panel_title_bar.png", (620, 20), 1.0)
paste("jh_panel_title_bar.png", (620, 100), 0.6)
paste("jh_panel_tip.png", (1060, 20), 1.5)

# ---- 图标行 ----
x = 380
for nm in ["jh_icon_map.png", "jh_icon_bag.png", "jh_icon_skill.png",
           "jh_icon_quest.png", "jh_icon_meridian.png", "jh_icon_system.png"]:
    if paste(nm, (x, 260), 0.6):
        x += 72

paste("jh_icon_selected.png", (380, 360), 0.6)

# ---- 花纹线 ----
if os.path.exists(os.path.join(UI, "jh_ornament_v.png")):
    orn = Image.open(os.path.join(UI, "jh_ornament_v.png")).convert("RGBA")
    orn = orn.resize((10, 600), Image.LANCZOS).rotate(-90, expand=True)
    canvas.alpha_composite(orn, (700, 200))

canvas.save(OUT)
print("saved:", OUT, canvas.size)
