# -*- coding: utf-8 -*-
"""把选中的原版 UI 素材合成到深色游戏背景上，肉眼校对观感。
输出 out_tex/ui_preview.png
"""
import os
from PIL import Image, ImageDraw

BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "godot", "assets")
UI = os.path.join(BASE, "ui")
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out_tex", "ui_preview.png")

W, H = 1400, 1500
canvas = Image.new("RGBA", (W, H), (18, 20, 24, 255))
# 一点纹理让背景不是纯色
d = ImageDraw.Draw(canvas)
for y in range(0, H, 40):
    d.line([(0, y), (W, y)], fill=(24, 27, 32, 255))

def paste(name, xy, box=None, label=None):
    p = os.path.join(UI, name)
    if not os.path.exists(p):
        print("MISS", name)
        return
    im = Image.open(p).convert("RGBA")
    if box:
        im = im.resize(box, Image.LANCZOS)
    canvas.alpha_composite(im, xy)
    if label:
        d.text((xy[0] + 4, xy[1] + 2), label, fill=(255, 220, 120, 255))
    print("OK  ", name, im.size)

y = 8
paste("jh_dialog_panel.png", (10, y), (1280, 164), "dialog_panel 1280x164")
y += 172
paste("jh_panel_main.png", (10, y), (700, 394), "panel_main 1024x576")
paste("jh_panel_quest.png", (720, y), (300, 410), "panel_quest")
y += 402
paste("jh_btn_normal.png", (10, y), (166, 61), "btn_normal")
paste("jh_btn_hover.png", (186, y), (166, 61), "hover")
paste("jh_btn_pressed.png", (362, y), (166, 61), "pressed")
paste("jh_btn_disable.png", (538, y), (166, 61), "disable")
paste("jh_choice_n.png", (720, y), (420, 54), "choice_n")
paste("jh_choice_h.png", (720, y + 60), (420, 54), "choice_h")
y += 124
paste("jh_panel_title_bar.png", (10, y), (423, 56), "title_bar")
paste("jh_panel_tip.png", (450, y), (100, 100), "tip 100x100")
paste("jh_battle_banner.png", (560, y - 20), (640, 138), "battle_banner")
paste("jh_portrait_frame.png", (10, y + 100), (425, 208), "portrait_frame")
paste("jh_battle_portrait.png", (450, y + 100), (412, 178), "battle_portrait")
y += 320
paste("jh_bar_bg.png", (10, y), (448, 36), "bar_bg")
paste("jh_bar_hp.png", (10, y + 40), (448, 36), "bar_hp(红)")
paste("jh_bar_mp.png", (10, y + 80), (448, 36), "bar_mp(蓝)")
paste("jh_bar_gauge_bg.png", (470, y), (235, 16), "gauge_bg 1:1")
paste("jh_bar_gauge.png", (470, y + 20), (235, 16), "gauge_fill")
paste("jh_skill_frame.png", (720, y), (108, 108), "skill_frame")
paste("jh_result_win.png", (10, y + 130), (700, 89), "result_win")
paste("jh_ornament_v.png", (840, y + 60), (12, 300), "ornament(rot90后=横线)")
paste("jh_icon_quest.png", (900, y), (111, 109), "icon_quest")

canvas.convert("RGB").save(OUT)
print("saved", OUT, canvas.size)
