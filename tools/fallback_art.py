#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
兜底美术生成器（Lead 用）

背景：art-dev 的精细美术还在赶工。为了让游戏首屏立刻不"裸奔"，
本脚本用最稳的程序化手法生成一批**够用**的关键资源：
  - 三张战斗背景（渐变 + 山峦剪影 + 雾气 + 月光）
  - 标题背景（水墨山峦 + 夕阳）
  - 游戏 logo（中文字 + 墨迹）
  - 暗角遮罩
  - 基础 tile（草/土/石，菱形带噪点）
  - 对话九宫格面板 / 按钮 / 血条

生成的文件名与 art-dev 完全一致。art-dev 的正式版本产出后会**直接覆盖**，
所以这里只追求"能看"，不追求"惊艳"。

用法：python tools/fallback_art.py
"""

import math
import random
import pathlib
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent / "godot" / "assets"
FONTS = pathlib.Path(r"C:\Windows\Fonts")

# ---------- 工具 ----------

def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(len(a)))


def vgrad(size, top, bottom):
    """垂直渐变"""
    w, h = size
    img = Image.new("RGB", (w, h), top)
    d = ImageDraw.Draw(img)
    for y in range(h):
        d.line([(0, y), (w, y)], fill=lerp(top, bottom, y / max(1, h - 1)))
    return img


def ridgeline(w, base_y, amp, seed, color, img, blur=0):
    """画一条山脊剪影"""
    rnd = random.Random(seed)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    pts = []
    x = -20
    # 叠加几个不同频率的正弦 + 噪声，得到自然的山形
    f1, f2, f3 = rnd.uniform(0.004, 0.008), rnd.uniform(0.012, 0.02), rnd.uniform(0.03, 0.05)
    p1, p2, p3 = rnd.uniform(0, 6.28), rnd.uniform(0, 6.28), rnd.uniform(0, 6.28)
    while x <= w + 20:
        y = base_y - (
            amp * (0.55 * math.sin(x * f1 + p1) + 0.3 * math.sin(x * f2 + p2) + 0.15 * math.sin(x * f3 + p3))
        )
        pts.append((x, y))
        x += 6
    pts += [(w + 20, img.size[1]), (-20, img.size[1])]
    d.polygon(pts, fill=color)
    if blur:
        layer = layer.filter(ImageFilter.GaussianBlur(blur))
    img.alpha_composite(layer)


def mist(img, y, height, color=(230, 235, 240, 38)):
    """一条水平雾气带"""
    w, h = img.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rectangle([0, y, w, y + height], fill=color)
    layer = layer.filter(ImageFilter.GaussianBlur(height / 3))
    img.alpha_composite(layer)


def moon(img, cx, cy, r, glow=(255, 250, 230)):
    """月亮 + 光晕"""
    w, h = img.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for k in range(10, 0, -1):
        rr = r * (1 + k * 0.55)
        a = int(8 + (10 - k) * 1.6)
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=glow + (a,))
    layer = layer.filter(ImageFilter.GaussianBlur(r * 0.5))
    img.alpha_composite(layer)
    d2 = ImageDraw.Draw(img)
    d2.ellipse([cx - r, cy - r, cx + r, cy + r], fill=glow + (255,))


def vignette(img, strength=170):
    """暗角"""
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(mask)
    d.ellipse([-w * 0.25, -h * 0.25, w * 1.25, h * 1.25], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(min(w, h) * 0.18))
    dark = Image.new("RGBA", (w, h), (0, 0, 0, strength))
    dark.putalpha(Image.eval(mask, lambda v: int((255 - v) * strength / 255)))
    img.alpha_composite(dark)


def find_cjk_font(size, prefer_bold=False):
    """找一个可用的中文字体"""
    cands = [
        "STXINGKA.TTF",   # 华文行楷
        "STKAITI.TTF",    # 华文楷体
        "STZHONGS.TTF",
        "STSONG.TTF",
        "simkai.ttf",
        "simhei.ttf",
        "msyhbd.ttc" if prefer_bold else "msyh.ttc",
        "msyh.ttc",
        "simsun.ttc",
    ]
    for c in cands:
        p = FONTS / c
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except Exception:
                continue
    return ImageFont.load_default()


# ---------- 背景 ----------

def battle_bg(name, sky_top, sky_bottom, ridge_colors, moon_pos=None, mist_y=None, seed=1):
    w, h = 1920, 1080
    img = vgrad((w, h), sky_top, sky_bottom).convert("RGBA")
    if moon_pos:
        moon(img, *moon_pos)
    for i, (base_y, amp, col, blur) in enumerate(ridge_colors):
        ridgeline(w, base_y, amp, seed + i * 7, col, img, blur)
    if mist_y:
        for my, mh in mist_y:
            mist(img, my, mh)
    vignette(img, 140)
    out = ROOT / "bg" / name
    out.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out, quality=92)
    print("  bg/" + name)


def gen_bg():
    print("[bg]")
    night_ridge = [
        (760, 150, (28, 34, 52, 255), 0),
        (880, 120, (18, 23, 38, 255), 0),
        (1000, 90, (10, 13, 24, 255), 0),
    ]
    battle_bg("battle_bg_village.png", (22, 28, 48), (58, 48, 62),
              night_ridge, moon_pos=(1520, 200, 62),
              mist_y=[(700, 90), (900, 70)], seed=11)

    forest_ridge = [
        (740, 130, (20, 40, 32, 255), 0),
        (870, 110, (14, 28, 24, 255), 0),
        (1010, 80, (8, 16, 14, 255), 0),
    ]
    battle_bg("battle_bg_forest.png", (30, 52, 44), (60, 70, 52),
              forest_ridge, moon_pos=(380, 180, 48),
              mist_y=[(700, 100), (880, 80)], seed=23)

    shrine_ridge = [
        (750, 140, (32, 30, 40, 255), 0),
        (880, 115, (22, 20, 30, 255), 0),
        (1010, 85, (12, 11, 18, 255), 0),
    ]
    img_args = dict(moon_pos=(980, 165, 70), mist_y=[(680, 110), (880, 90)], seed=37)
    battle_bg("battle_bg_shrine.png", (26, 24, 38), (62, 52, 58), shrine_ridge, **img_args)


def gen_title_bg():
    print("[title]")
    w, h = 1920, 1080
    img = vgrad((w, h), (34, 30, 44), (92, 66, 58)).convert("RGBA")
    # 夕阳
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for k in range(12, 0, -1):
        rr = 90 * (1 + k * 0.7)
        d.ellipse([980 - rr, 640 - rr, 980 + rr, 640 + rr],
                  fill=(255, 168, 96, int(6 + (12 - k) * 1.5)))
    layer = layer.filter(ImageFilter.GaussianBlur(50))
    img.alpha_composite(layer)

    ridgeline(w, 700, 190, 3, (44, 40, 56, 255), img)
    ridgeline(w, 780, 150, 17, (32, 30, 44, 255), img)
    ridgeline(w, 860, 120, 29, (20, 19, 30, 255), img)
    mist(img, 690, 120, (250, 230, 210, 46))
    mist(img, 830, 100, (250, 235, 215, 34))
    vignette(img, 150)
    img.convert("RGB").save(ROOT / "ui" / "title_bg.png", quality=94)
    print("  ui/title_bg.png")


def gen_logo():
    print("[logo]")
    w, h = 900, 300
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    # 墨迹底
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rnd = random.Random(5)
    for _ in range(26):
        cx, cy = rnd.uniform(120, w - 120), rnd.uniform(110, h - 70)
        rr = rnd.uniform(40, 120)
        d.ellipse([cx - rr, cy - rr * 0.5, cx + rr, cy + rr * 0.5],
                  fill=(18, 22, 30, rnd.randint(10, 26)))
    layer = layer.filter(ImageFilter.GaussianBlur(18))
    img.alpha_composite(layer)

    font = find_cjk_font(190)
    text = "沧海行"
    d = ImageDraw.Draw(img)
    # 文字居中
    try:
        box = d.textbbox((0, 0), text, font=font)
        tw, th = box[2] - box[0], box[3] - box[1]
    except Exception:
        tw, th = 600, 190
    x, y = (w - tw) / 2 - 10, (h - th) / 2 - 34

    # 描边 + 金色渐变
    for dx, dy in [(-4, 0), (4, 0), (0, -4), (0, 4), (-3, -3), (3, 3), (-3, 3), (3, -3)]:
        d.text((x + dx, y + dy), text, font=font, fill=(12, 14, 20, 235))
    d.text((x, y), text, font=font, fill=(232, 202, 128, 255))

    # 副标题
    f2 = find_cjk_font(40)
    sub = "一柄断剑 · 半卷江湖"
    try:
        b2 = d.textbbox((0, 0), sub, font=f2)
        sw = b2[2] - b2[0]
    except Exception:
        sw = 400
    d.text(((w - sw) / 2, h - 78), sub, font=f2, fill=(200, 178, 140, 220))

    ROOT.joinpath("ui").mkdir(parents=True, exist_ok=True)
    img.save(ROOT / "ui" / "logo.png")
    print("  ui/logo.png")


def gen_vignette():
    w, h = 1920, 1080
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    mask = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(mask)
    d.ellipse([-w * 0.2, -h * 0.2, w * 1.2, h * 1.2], fill=0)
    mask = mask.filter(ImageFilter.GaussianBlur(min(w, h) * 0.16))
    dark = Image.new("RGBA", (w, h), (0, 0, 0, 210))
    dark.putalpha(mask)
    img.alpha_composite(dark)
    img.save(ROOT / "ui" / "vignette.png")
    print("  ui/vignette.png")


# ---------- Tiles ----------

def diamond_tile(name, base, spec, edge):
    """128x64 菱形 tile"""
    w, h = 128, 64
    S = 4  # 超采样
    img = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pts = [(w * S // 2, 2), (w * S - 2, h * S // 2), (w * S // 2, h * S - 2), (2, h * S // 2)]
    d.polygon(pts, fill=base + (255,))

    # 噪点纹理
    rnd = random.Random(hash(name) & 0xFFFF)
    for _ in range(260):
        px = rnd.randint(8, w * S - 8)
        py = rnd.randint(8, h * S - 8)
        # 限制在菱形内
        dx = abs(px - w * S / 2) / (w * S / 2)
        dy = abs(py - h * S / 2) / (h * S / 2)
        if dx + dy > 1.0:
            continue
        c = spec if rnd.random() < 0.6 else tuple(max(0, v - 14) for v in spec)
        d.ellipse([px - 3, py - 2, px + 3, py + 2], fill=c + (rnd.randint(40, 110),))

    # 边缘高光
    d.line([pts[0], pts[1]], fill=edge + (170,), width=3 * S)
    d.line([pts[3], pts[0]], fill=tuple(max(0, v - 20) for v in edge) + (140,), width=2 * S)

    img = img.resize((w, h), Image.LANCZOS)
    out = ROOT / "tiles" / name
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    print("  tiles/" + name)


def gen_tiles():
    print("[tiles]")
    diamond_tile("grass.png", (108, 142, 88), (128, 166, 100), (150, 186, 116))
    diamond_tile("grass_dark.png", (78, 108, 68), (96, 130, 80), (118, 152, 96))
    diamond_tile("dirt.png", (150, 118, 82), (170, 136, 96), (188, 156, 114))
    diamond_tile("stone.png", (128, 126, 124), (150, 148, 146), (176, 174, 172))


# ---------- UI ----------

def nine_patch(name, w, h, fill, border, radius, accent=None):
    S = 4
    img = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w * S - 1, h * S - 1], radius=radius * S, fill=fill, outline=border, width=4 * S)
    if accent:
        d.rounded_rectangle(
            [8 * S, 8 * S, w * S - 8 * S, h * S - 8 * S],
            radius=(radius - 4) * S, outline=accent, width=2 * S,
        )
    img = img.resize((w, h), Image.LANCZOS)
    out = ROOT / "ui" / name
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    print("  ui/" + name)


def gen_ui():
    print("[ui]")
    nine_patch("panel_dialogue.png", 1200, 260, (28, 24, 22, 232), (196, 164, 108, 255), 22,
               accent=(120, 96, 60, 160))
    nine_patch("panel_main.png", 800, 600, (26, 24, 26, 235), (188, 160, 110, 255), 20,
               accent=(110, 90, 60, 150))
    nine_patch("btn_normal.png", 280, 72, (46, 40, 36, 240), (176, 146, 96, 255), 14)
    nine_patch("btn_hover.png", 280, 72, (72, 60, 44, 246), (226, 192, 124, 255), 14)
    nine_patch("btn_pressed.png", 280, 72, (34, 30, 26, 250), (150, 124, 82, 255), 14)

    # 血条/内力条
    def bar(name, w, h, bgc, fillc):
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([0, 0, w - 1, h - 1], radius=h // 2, fill=bgc, outline=(20, 18, 16, 220), width=2)
        if fillc:
            d.rounded_rectangle([3, 3, w - 4, h - 4], radius=(h - 6) // 2, fill=fillc)
        out = ROOT / "ui" / name
        out.parent.mkdir(parents=True, exist_ok=True)
        img.save(out)
        print("  ui/" + name)

    bar("hp_bar_bg.png", 320, 28, (40, 26, 24, 230), None)
    bar("hp_bar_fill.png", 320, 28, (0, 0, 0, 0), (196, 68, 62, 255))
    bar("mp_bar_bg.png", 320, 20, (24, 30, 44, 230), None)
    bar("mp_bar_fill.png", 320, 20, (0, 0, 0, 0), (74, 132, 210, 255))
    bar("gauge_bg.png", 200, 16, (30, 28, 26, 230), None)
    bar("gauge_fill.png", 200, 16, (0, 0, 0, 0), (226, 188, 108, 255))


# ---------- FX ----------

def gen_fx():
    print("[fx]")

    def fx(name, size, draw_fn):
        S = 2
        img = Image.new("RGBA", (size * S, size * S), (0, 0, 0, 0))
        draw_fn(ImageDraw.Draw(img), size * S)
        img = img.resize((size, size), Image.LANCZOS)
        out = ROOT / "fx" / name
        out.parent.mkdir(parents=True, exist_ok=True)
        img.save(out)
        print("  fx/" + name)

    def slash(d, S):
        c = S // 2
        for i, (r, a, wd) in enumerate([(S * 0.44, 40, 26), (S * 0.42, 110, 16), (S * 0.40, 230, 7)]):
            d.arc([c - r, c - r, c + r, c + r], start=205, end=335,
                  fill=(190, 226, 255, a), width=wd)
        # 刀尖亮斑
        d.ellipse([S * 0.78, S * 0.18, S * 0.92, S * 0.32], fill=(255, 255, 255, 220))

    def impact(d, S):
        c = S // 2
        rnd = random.Random(9)
        for k in range(14):
            ang = k * (360 / 14) + rnd.uniform(-8, 8)
            ln = S * rnd.uniform(0.26, 0.46)
            rad = math.radians(ang)
            x2, y2 = c + ln * math.cos(rad), c + ln * math.sin(rad)
            d.line([c, c, x2, y2], fill=(255, 236, 190, rnd.randint(150, 235)), width=int(S * 0.02) + 2)
        for r, a in [(S * 0.3, 60), (S * 0.2, 130), (S * 0.1, 235)]:
            d.ellipse([c - r, c - r, c + r, c + r], fill=(255, 245, 215, a))

    def heal(d, S):
        c = S // 2
        for r, a in [(S * 0.44, 30), (S * 0.34, 60), (S * 0.24, 100)]:
            d.ellipse([c - r, c - r, c + r, c + r], outline=(150, 240, 180, a), width=int(S * 0.03) + 2)
        # 升起的十字
        d.rectangle([c - S * 0.035, c - S * 0.16, c + S * 0.035, c + S * 0.16], fill=(200, 255, 214, 220))
        d.rectangle([c - S * 0.16, c - S * 0.035, c + S * 0.16, c + S * 0.035], fill=(200, 255, 214, 220))

    def dust(d, S):
        c = S // 2
        for r, a in [(S * 0.4, 40), (S * 0.3, 70), (S * 0.18, 110)]:
            d.ellipse([c - r, c - r * 0.6, c + r, c + r * 0.6], fill=(210, 200, 178, a))

    fx("slash.png", 256, slash)
    fx("impact.png", 192, impact)
    fx("heal_glow.png", 192, heal)
    fx("dust.png", 128, dust)


def main():
    print("生成兜底美术 ->", ROOT)
    gen_bg()
    gen_title_bg()
    gen_logo()
    gen_vignette()
    gen_tiles()
    gen_ui()
    gen_fx()
    print("\n完成。art-dev 的正式版本产出后会覆盖同名文件。")


if __name__ == "__main__":
    main()
