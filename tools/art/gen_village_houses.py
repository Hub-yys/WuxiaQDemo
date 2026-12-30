# -*- coding: utf-8 -*-
"""梧桐村建筑重绘：每栋建筑有独立的轮廓与形制（不再共用一套模板）。

输出到 godot/assets/deco/：
    house_head.png     村长家 · 梧桐大院（院墙 + 门楼 + 歇山顶正屋 + 厢房）
    house_inn.png      客栈 · 两层楼阁（重檐 + 走廊栏杆 + 酒旗）
    house_yaopo.png    药庐 · 茅草屋（圆茅草顶 + 石烟囱 + 晾药架）
    house_forge.png    铁匠铺 · 石砌 + 敞棚（高砖烟囱 + 炉火 + 铁砧）
    cottage_log.png    民居 · 原木小屋（陡人字顶 + 圆窗 + 柴堆）
    cottage_earth.png  民居 · 夯土农舍（夯土墙 + 吊脚谷仓）
    cottage_loft.png   民居 · 阁楼木屋（两层 + 露台晾衣）
    shed.png           柴房 · 四柱敞棚
    gate_arch.png      村口牌坊
    notice_board.png   告示牌

约定：贴图锚点 = 底边中点 = 门口地面，所以每栋建筑的大门都画在水平中线上。
用法：python gen_village_houses.py
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(APP, "godot", "assets", "deco")
FONT = "C:/Windows/Fonts/msyhbd.ttc"

SS = 4
INK = (52, 38, 30, 255)

# ── 配色 ────────────────────────────────────────────────────────────
PLASTER = (238, 230, 214)
PLASTER_D = (216, 205, 184)
STONE = (158, 158, 152)
STONE_D = (122, 122, 118)
STONE_L = (184, 184, 178)
WOOD = (168, 118, 74)
WOOD_D = (126, 86, 54)
WOOD_DD = (92, 62, 40)
WOOD_L = (202, 154, 104)
ROOF_BLUE = (64, 80, 108)
ROOF_BLUE_L = (96, 116, 148)
ROOF_GREEN = (56, 86, 76)
ROOF_GREEN_L = (86, 122, 108)
ROOF_RED = (146, 66, 50)
ROOF_RED_L = (182, 96, 74)
THATCH = (198, 162, 94)
THATCH_D = (156, 120, 62)
THATCH_L = (226, 196, 128)
EARTH = (208, 172, 114)
EARTH_D = (176, 140, 88)
EARTH_L = (226, 194, 140)
WIN = (242, 208, 122)
WIN_D = (208, 162, 82)
LANTERN = (204, 50, 42)
LANTERN_L = (238, 100, 74)
GOLD = (224, 182, 98)
DARK = (40, 30, 26)


# ── 画布 ────────────────────────────────────────────────────────────
class Cv:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        # 阴影单独一层：它不能参与描边，否则半透明边缘会被描成硬边椭圆
        self.sh = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def _s(self, pts):
        return [(x * SS, y * SS) for x, y in pts]

    def poly(self, pts, fill=None, ink=1.5):
        p = self._s(pts)
        if fill is not None:
            self.d.polygon(p, fill=fill)
        if ink:
            self.d.line(p + [p[0]], fill=INK,
                        width=max(1, int(round(ink * SS))), joint="curve")

    def rect(self, x0, y0, x1, y1, fill=None, ink=1.5):
        self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fill, ink)

    def line(self, pts, fill, w=1.0):
        self.d.line(self._s(pts), fill=fill,
                    width=max(1, int(round(w * SS))), joint="curve")

    def ell(self, x0, y0, x1, y1, fill=None, ink=1.5):
        self.d.ellipse([x0 * SS, y0 * SS, x1 * SS, y1 * SS], fill=fill,
                       outline=INK if ink else None,
                       width=max(1, int(round(ink * SS))))

    def arc(self, x0, y0, x1, y1, a0, a1, fill, w=1.5):
        self.d.arc([x0 * SS, y0 * SS, x1 * SS, y1 * SS], a0, a1, fill=fill,
                   width=max(1, int(round(w * SS))))

    def text(self, xy, s, size, fill, anchor="mm"):
        f = ImageFont.truetype(FONT, int(size * SS))
        self.d.text((xy[0] * SS, xy[1] * SS), s, font=f, fill=fill, anchor=anchor)

    def blend(self, pts, color):
        layer = Image.new("RGBA", self.im.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).polygon(self._s(pts), fill=color)
        self.im.alpha_composite(layer)
        self.d = ImageDraw.Draw(self.im)

    def finish(self, outline=2):
        im = _outline(self.im.resize((self.w, self.h), Image.LANCZOS), INK, outline)
        out = self.sh.resize((self.w, self.h), Image.LANCZOS)
        out.alpha_composite(im)
        return out


def _outline(img, color=INK, width=2):
    """给不透明区域外扩一圈描边。"""
    a = np.array(img)
    op = a[:, :, 3] > 8
    edge = np.zeros_like(op)
    for _ in range(width):
        cur = op | edge
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            sh = np.zeros_like(cur)
            h, w = cur.shape
            xs = slice(max(0, dx), w + min(0, dx))
            ys = slice(max(0, dy), h + min(0, dy))
            xd = slice(max(0, -dx), w - max(0, dx))
            yd = slice(max(0, -dy), h - max(0, dy))
            sh[ys, xs] = cur[yd, xd]
            edge |= sh
        edge &= ~op
    a[edge] = color
    return Image.fromarray(a, "RGBA")


def ground_shadow(cv, cx, cy, rx, ry, alpha=74):
    layer = Image.new("RGBA", cv.sh.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse(
        [(cx - rx) * SS, (cy - ry) * SS, (cx + rx) * SS, (cy + ry) * SS],
        fill=(18, 26, 16, alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(5 * SS))
    cv.sh.alpha_composite(layer)


def speckle(cv, x0, y0, x1, y1, n, color, rmin=1.0, rmax=3.0, seed=1):
    rng = np.random.default_rng(seed)
    for _ in range(n):
        x = rng.uniform(x0, x1)
        y = rng.uniform(y0, y1)
        r = rng.uniform(rmin, rmax)
        cv.d.ellipse([(x - r) * SS, (y - r * 0.7) * SS, (x + r) * SS, (y + r * 0.7) * SS],
                     fill=color)


# ── 构件 ────────────────────────────────────────────────────────────
def roof_outline(x0, x1, y_top, y_bot, inset, lift, span=46):
    """庑殿/歇山式屋顶：上窄下宽的梯形，两角起翘。"""
    pts = [(x0 + inset, y_top), (x1 - inset, y_top), (x1, y_bot - lift)]
    for i in range(1, 7):
        t = i / 6.0
        pts.append((x1 - span * t, y_bot - lift * (1 - t) ** 2))
    for i in range(1, 7):
        t = i / 6.0
        pts.append((x0 + span * (1 - t), y_bot - lift * t ** 2))
    pts.append((x0, y_bot - lift))
    return pts


def tile_roof(cv, x0, x1, y_top, y_bot, inset, base, light, dark,
              lift=14, rows=4, pitch=13, ridge=True):
    pts = roof_outline(x0, x1, y_top, y_bot, inset, lift)
    cv.poly(pts, base)
    # 瓦垄
    n = max(3, int((x1 - x0) / pitch))
    for i in range(1, n):
        t = i / float(n)
        xt = x0 + inset + (x1 - x0 - 2 * inset) * t
        xb = x0 + (x1 - x0) * t
        cv.line([(xt, y_top + 3), (xb, y_bot - 5)], dark, 1.1)
        cv.line([(xt + 2.5, y_top + 3), (xb + 2.5, y_bot - 5)], light, 0.8)
    # 瓦当横向分档
    for r in range(1, rows):
        k = r / float(rows)
        yy = y_top + (y_bot - y_top) * k
        ins = inset * (1 - k)
        cv.line([(x0 + ins + 4, yy), (x1 - ins - 4, yy)], dark, 0.9)
    # 檐口
    eave = [(x0, y_bot - lift), (x1, y_bot - lift), (x1 - 6, y_bot - lift + 6),
            (x0 + 6, y_bot - lift + 6)]
    cv.poly([(x0 + 3, y_bot - lift - 4), (x1 - 3, y_bot - lift - 4),
             (x1 - 3, y_bot - lift + 3), (x0 + 3, y_bot - lift + 3)], dark, 1.2)
    # 正脊
    if ridge:
        cv.rect(x0 + inset - 8, y_top - 9, x1 - inset + 8, y_top + 3, dark, 1.4)
        for sx in (x0 + inset - 8, x1 - inset + 8):
            cv.poly([(sx - 7, y_top - 9), (sx + 7, y_top - 9),
                     (sx + 4, y_top - 22), (sx - 4, y_top - 22)], base, 1.3)


def gable_roof(cv, apex, x0, x1, y_bot, base, light, dark, pitch=12, overhang=6):
    """人字顶：正面看到的是三角形山墙 + 出挑的檐。"""
    ax, ay = apex
    pts = [(ax, ay), (x1, y_bot), (x0, y_bot)]
    cv.poly(pts, base)
    # 檐边厚度
    cv.poly([(ax, ay), (x1 + overhang, y_bot + 5), (x1 - 4, y_bot + 5)], dark, 1.3)
    cv.poly([(ax, ay), (x0 - overhang, y_bot + 5), (x0 + 4, y_bot + 5)], dark, 1.3)
    # 瓦垄（沿坡面）
    n = max(3, int((x1 - x0) / pitch))
    for i in range(1, n):
        t = i / float(n)
        xb = x0 + (x1 - x0) * t
        # 从屋脊到檐口的斜线
        cv.line([(ax + (xb - ax) * 0.08, ay + (y_bot - ay) * 0.08), (xb, y_bot)],
                dark, 1.0)
    for r in range(1, 4):
        k = r / 4.0
        yy = ay + (y_bot - ay) * k
        half = (x1 - x0) * 0.5 * k
        cv.line([(ax - half + 3, yy), (ax + half - 3, yy)], light, 0.8)
    # 脊饰
    cv.rect(ax - 5, ay - 8, ax + 5, ay + 4, dark, 1.2)


def thatch_roof(cv, x0, x1, y_top, y_bot, base=THATCH, dark=THATCH_D,
                light=THATCH_L, seed=3):
    """茅草顶：圆鼓鼓的坡顶 + 参差的草檐。"""
    rng = np.random.default_rng(seed)
    span = y_bot - 18 - y_top
    pts = []
    n = 22
    for i in range(n + 1):                      # 圆肩拱顶
        k = 2.0 * i / n - 1.0
        x = x0 + (x1 - x0) * (i / float(n))
        prof = 1.0 - (1.0 - abs(k) ** 2.4) ** 0.55
        pts.append((x, y_top + span * prof))
    # 参差草檐
    xs = x1 - 4
    while xs > x0 + 4:
        w = rng.uniform(9, 17)
        pts.append((xs, y_bot + rng.uniform(-5, 4)))
        xs -= w
        pts.append((xs, y_bot - rng.uniform(0, 7)))
    pts.append((x0 + 4, y_bot - 18))
    cv.poly(pts, base)
    # 草束笔触
    for _ in range(int((x1 - x0) * 1.1)):
        x = rng.uniform(x0 + 16, x1 - 16)
        k = 2.0 * (x - x0) / float(x1 - x0) - 1.0
        prof = 1.0 - (1.0 - abs(k) ** 2.4) ** 0.55
        ytop = y_top + span * prof + 12
        if ytop >= y_bot - 10:
            continue
        y = rng.uniform(ytop, y_bot - 10)
        ln = rng.uniform(10, 22)
        col = light if rng.random() < 0.55 else dark
        cv.line([(x, y), (x + rng.uniform(-3, 3), y + ln)], col, 1.0)
    # 檐下阴影
    cv.blend([(x0 + 10, y_bot - 14), (x1 - 10, y_bot - 14),
              (x1 - 4, y_bot - 2), (x0 + 4, y_bot - 2)], (60, 44, 26, 90))
    # 压顶草绳
    cv.line([(x0 + 40, y_top + 14), (x1 - 40, y_top + 14)], dark, 2.0)


def thatch_gable(cv, apex, x0, x1, y_bot, base=THATCH, dark=THATCH_D,
                 light=THATCH_L, seed=5):
    """茅草人字顶：三角形 + 参差草檐（和圆拱茅草顶区分开）。"""
    rng = np.random.default_rng(seed)
    ax, ay = apex
    pts = [(ax, ay), (x1, y_bot - 6)]
    xs = x1
    while xs > x0 + 6:
        w = rng.uniform(9, 16)
        pts.append((xs, y_bot + rng.uniform(-4, 5)))
        xs -= w
        pts.append((xs, y_bot - rng.uniform(0, 6)))
    pts.append((x0, y_bot - 6))
    cv.poly(pts, base)
    for _ in range(int((x1 - x0) * 0.9)):
        k = rng.uniform(0.06, 0.94)
        xb = x0 + (x1 - x0) * k
        t = rng.uniform(0.25, 0.95)
        x = ax + (xb - ax) * t
        y = ay + (y_bot - ay) * t
        if y > y_bot - 10:
            continue
        ln = rng.uniform(8, 18)
        col = light if rng.random() < 0.55 else dark
        cv.line([(x, y), (x + (xb - ax) * 0.06, y + ln)], col, 1.0)
    cv.poly([(ax, ay), (x1 + 5, y_bot - 2), (x1 - 6, y_bot - 2)], dark, 1.2)
    cv.poly([(ax, ay), (x0 - 5, y_bot - 2), (x0 + 6, y_bot - 2)], dark, 1.2)
    cv.rect(ax - 5, ay - 8, ax + 5, ay + 4, dark, 1.2)


def stone_base(cv, x0, y0, x1, y1, seed=5):
    cv.rect(x0, y0, x1, y1, STONE)
    rng = np.random.default_rng(seed)
    rows = max(1, int((y1 - y0) / 11))
    rh = (y1 - y0) / float(rows)
    for r in range(rows):
        yy = y0 + r * rh
        cv.line([(x0, yy), (x1, yy)], STONE_D, 0.9)
        off = 0 if r % 2 == 0 else 11
        x = x0 + off
        while x < x1:
            cv.line([(x, yy), (x, yy + rh)], STONE_D, 0.9)
            if rng.random() < 0.35:
                cv.d.rectangle([x * SS, yy * SS, (x + 18) * SS, (yy + rh) * SS],
                               fill=STONE_L)
            x += 22
    cv.rect(x0, y0, x1, y1, None, 1.5)


def plaster_wall(cv, x0, y0, x1, y1, base=PLASTER, shade=PLASTER_D, seed=7):
    cv.rect(x0, y0, x1, y1, base)
    speckle(cv, x0 + 4, y0 + 4, x1 - 4, y1 - 4, int((x1 - x0) * (y1 - y0) / 900),
            shade, 1.5, 4.5, seed)
    cv.rect(x0, y0, x1, y1, None, 1.5)


def plank_wall(cv, x0, y0, x1, y1, base=WOOD, dark=WOOD_D, light=WOOD_L,
               vertical=True, pitch=15, seed=9):
    cv.rect(x0, y0, x1, y1, base)
    rng = np.random.default_rng(seed)
    if vertical:
        x = x0 + pitch
        while x < x1 - 2:
            cv.line([(x, y0), (x, y1)], dark, 1.0)
            x += pitch
        for _ in range(int((x1 - x0) / 26)):
            xx = rng.uniform(x0 + 4, x1 - 4)
            cv.line([(xx, y0 + rng.uniform(4, 12)), (xx, y1 - rng.uniform(4, 12))],
                    light, 0.8)
    else:
        y = y0 + pitch
        while y < y1 - 2:
            cv.line([(x0, y), (x1, y)], dark, 1.0)
            y += pitch
        for _ in range(int((y1 - y0) / 14)):
            yy = rng.uniform(y0 + 3, y1 - 3)
            cv.line([(x0 + rng.uniform(4, 20), yy), (x1 - rng.uniform(4, 20), yy)],
                    light, 0.8)
    cv.rect(x0, y0, x1, y1, None, 1.5)


def lattice_window(cv, x0, y0, x1, y1, cols=3, rows=3, frame=WOOD_D, glow=WIN):
    cv.rect(x0, y0, x1, y1, glow)
    cv.blend([(x0, y0), (x1, y0), (x1, y0 + (y1 - y0) * 0.45), (x0, y0 + (y1 - y0) * 0.45)],
             (255, 236, 170, 120))
    for c in range(1, cols):
        x = x0 + (x1 - x0) * c / float(cols)
        cv.line([(x, y0), (x, y1)], frame, 1.2)
    for r in range(1, rows):
        y = y0 + (y1 - y0) * r / float(rows)
        cv.line([(x0, y), (x1, y)], frame, 1.2)
    cv.rect(x0, y0, x1, y1, None, 2.0)
    cv.rect(x0 - 3, y0 - 3, x1 + 3, y1 + 3, None, 1.2)


def round_window(cv, cx, cy, r, frame=WOOD_D, glow=WIN):
    cv.ell(cx - r, cy - r, cx + r, cy + r, glow)
    cv.line([(cx - r, cy), (cx + r, cy)], frame, 1.3)
    cv.line([(cx, cy - r), (cx, cy + r)], frame, 1.3)
    cv.ell(cx - r, cy - r, cx + r, cy + r, None, 2.2)


def double_door(cv, cx, y0, y1, w, open_gap=0.0):
    x0, x1 = cx - w * 0.5, cx + w * 0.5
    cv.rect(x0, y0, x1, y1, WOOD)
    cv.line([(cx, y0), (cx, y1)], WOOD_DD, 1.6)
    for sx in (x0 + w * 0.22, x1 - w * 0.22):
        cv.line([(sx, y0 + 6), (sx, y1 - 6)], WOOD_D, 0.9)
    cv.ell(cx - 9, (y0 + y1) * 0.5 - 5, cx - 3, (y0 + y1) * 0.5 + 5, GOLD, 1.2)
    cv.ell(cx + 3, (y0 + y1) * 0.5 - 5, cx + 9, (y0 + y1) * 0.5 + 5, GOLD, 1.2)
    cv.rect(x0 - 4, y0 - 5, x1 + 4, y0 + 3, WOOD_D, 1.4)


def lantern(cv, cx, cy, r=11, tassel=True):
    cv.line([(cx, cy - r - 8), (cx, cy - r)], INK, 1.2)
    cv.ell(cx - r, cy - r * 1.15, cx + r, cy + r * 1.15, LANTERN)
    cv.ell(cx - r * 0.5, cy - r * 0.9, cx - r * 0.05, cy + r * 0.5, LANTERN_L, 0)
    cv.rect(cx - r * 0.6, cy - r * 1.3, cx + r * 0.6, cy - r * 1.05, GOLD, 1.0)
    cv.rect(cx - r * 0.6, cy + r * 1.05, cx + r * 0.6, cy + r * 1.3, GOLD, 1.0)
    if tassel:
        cv.line([(cx, cy + r * 1.3), (cx, cy + r * 2.3)], GOLD, 1.6)


def chimney(cv, x0, y0, x1, y1, smoke=True, seed=11):
    cv.rect(x0, y0, x1, y1, (150, 96, 78))
    rng = np.random.default_rng(seed)
    rows = int((y1 - y0) / 10)
    rh = (y1 - y0) / float(max(1, rows))
    for r in range(rows):
        yy = y0 + r * rh
        cv.line([(x0, yy), (x1, yy)], (108, 66, 52), 0.9)
        off = 0 if r % 2 == 0 else 9
        x = x0 + off
        while x < x1:
            cv.line([(x, yy), (x, yy + rh)], (108, 66, 52), 0.9)
            x += 18
    cv.rect(x0 - 4, y0 - 8, x1 + 4, y0 + 4, (118, 74, 58), 1.4)
    cv.rect(x0, y0, x1, y1, None, 1.5)
    if smoke:
        cx = (x0 + x1) * 0.5
        for i, (dx, dy, r) in enumerate(((4, -14, 12), (-6, -30, 16), (8, -48, 20))):
            cv.d.ellipse([(cx + dx - r) * SS, (y0 + dy - r) * SS,
                          (cx + dx + r) * SS, (y0 + dy + r * 0.8) * SS],
                         fill=(226, 226, 222, 150 - i * 30))


def steps(cv, x0, x1, y0, y1, n=2):
    for i in range(n):
        k = i / float(n)
        cv.rect(x0 - i * 6, y0 + (y1 - y0) * k, x1 + i * 6,
                y0 + (y1 - y0) * (k + 1.0 / n), STONE_L if i % 2 == 0 else STONE, 1.2)


# ── 建筑 ────────────────────────────────────────────────────────────
def house_head():
    """村长家：院墙 + 门楼 + 歇山顶正屋 + 左侧厢房。全村最宽的一栋。"""
    W, H = 520, 400
    cv = Cv(W, H)
    ground_shadow(cv, 260, 380, 250, 15)

    # 正屋（歇山顶，山花朝前）
    plaster_wall(cv, 132, 152, 388, 300, seed=21)
    for wx in (158, 238, 318):
        lattice_window(cv, wx, 162, wx + 44, 202, 3, 2)
    tile_roof(cv, 96, 424, 54, 154, 52, ROOF_BLUE, ROOF_BLUE_L, (38, 50, 70),
              lift=18, rows=4, pitch=13)
    # 山花（歇山顶正中的三角，从正脊一直落到檐口上方）
    cv.poly([(260, 54), (336, 136), (184, 136)], (234, 224, 202), 1.5)
    cv.poly([(260, 74), (318, 130), (202, 130)], ROOF_BLUE, 1.2)
    cv.ell(252, 96, 268, 112, GOLD, 1.0)

    # 左侧厢房
    plaster_wall(cv, 26, 206, 122, 320, seed=22)
    lattice_window(cv, 46, 232, 100, 274, 3, 2)
    tile_roof(cv, 6, 140, 164, 210, 30, ROOF_BLUE, ROOF_BLUE_L, (38, 50, 70),
              lift=10, rows=3, pitch=12)

    # 院墙 + 瓦顶
    plaster_wall(cv, 18, 272, 502, 372, seed=23)
    tile_roof(cv, 10, 510, 256, 278, 6, ROOF_BLUE, ROOF_BLUE_L, (38, 50, 70),
              lift=6, rows=2, pitch=12, ridge=False)
    # 漏窗
    for wx in (62, 128, 392, 458):
        cv.ell(wx - 15, 300, wx + 15, 334, (72, 86, 96), 1.4)
        cv.line([(wx - 15, 317), (wx + 15, 317)], (58, 70, 80), 1.0)
        cv.line([(wx, 300), (wx, 334)], (58, 70, 80), 1.0)

    # 门楼
    plaster_wall(cv, 186, 258, 334, 372, base=(246, 240, 226), seed=24)
    for px in (186, 322):
        cv.rect(px, 258, px + 12, 372, WOOD_D, 1.3)
    tile_roof(cv, 172, 348, 226, 278, 26, ROOF_BLUE, ROOF_BLUE_L, (38, 50, 70),
              lift=16, rows=3, pitch=12)
    cv.rect(206, 282, 314, 302, (112, 72, 44), 1.4)          # 门楣
    cv.text((260, 292), "梧桐", 15, GOLD)
    double_door(cv, 260, 308, 372, 76)
    steps(cv, 210, 310, 372, 390, 2)
    # 抱鼓石
    for sx in (196, 324):
        cv.rect(sx - 12, 346, sx + 12, 376, STONE_L, 1.3)
        cv.ell(sx - 13, 328, sx + 13, 354, STONE, 1.3)
    lantern(cv, 172, 310, 11)
    lantern(cv, 348, 310, 11)
    return cv.finish()


def house_inn():
    """客栈：两层楼阁，重檐 + 二层走廊栏杆 + 一排红灯笼 + 酒旗。全村最高。"""
    W, H = 500, 470
    cv = Cv(W, H)
    ground_shadow(cv, 230, 452, 210, 15)

    # 酒旗杆（在建筑右后方）
    cv.rect(452, 46, 460, 452, WOOD_DD, 1.3)
    cv.poly([(460, 62), (498, 70), (498, 178), (460, 170)], LANTERN, 1.4)
    cv.text((479, 118), "酒", 26, GOLD)

    # 二层
    plaster_wall(cv, 66, 158, 394, 282, seed=31)
    for wx in (86, 196, 306):
        lattice_window(cv, wx, 176, wx + 68, 228, 4, 3)
    # 二层走廊：栏杆 + 檐柱
    cv.rect(52, 236, 408, 250, WOOD, 1.4)
    for px in range(56, 408, 22):
        cv.line([(px, 250), (px, 282)], WOOD_DD, 1.6)
    cv.rect(52, 268, 408, 282, WOOD_D, 1.4)
    for px in (58, 160, 262, 364):
        cv.rect(px, 236, px + 10, 282, WOOD_D, 1.2)

    # 腰檐
    tile_roof(cv, 22, 438, 268, 306, 40, ROOF_GREEN, ROOF_GREEN_L, (34, 58, 50),
              lift=16, rows=3, pitch=13, ridge=False)

    # 一层
    plaster_wall(cv, 46, 306, 414, 440, seed=32)
    for px in (56, 150, 300, 394):
        cv.rect(px, 306, px + 12, 440, WOOD_D, 1.3)          # 檐柱
    lattice_window(cv, 78, 344, 148, 404, 4, 3)
    lattice_window(cv, 312, 344, 382, 404, 4, 3)
    # 大门：敞开，里面透出灯光
    cv.rect(176, 330, 284, 440, (58, 40, 30), 1.6)
    cv.blend([(180, 372), (280, 372), (280, 438), (180, 438)], (250, 190, 96, 150))
    cv.rect(176, 318, 284, 334, WOOD_D, 1.4)                  # 门楣
    cv.text((230, 326), "客栈", 14, GOLD)
    for sx in (176, 284):
        cv.line([(sx, 334), (sx, 440)], WOOD_DD, 2.0)
    cv.line([(230, 334), (230, 440)], (92, 62, 40), 1.2)
    stone_base(cv, 40, 428, 420, 446, seed=33)

    # 上檐
    tile_roof(cv, 34, 426, 46, 176, 46, ROOF_GREEN, ROOF_GREEN_L, (34, 58, 50),
              lift=20, rows=4, pitch=13)
    # 檐下灯笼
    for lx in (86, 152, 308, 374):
        lantern(cv, lx, 326, 10)
    return cv.finish()


def house_yaopo():
    """药庐：圆茅草顶矮屋 + 石烟囱 + 屋前晾药架。"""
    W, H = 400, 320
    cv = Cv(W, H)
    ground_shadow(cv, 200, 302, 190, 14)

    chimney(cv, 296, 22, 326, 130, smoke=True, seed=41)

    plank_wall(cv, 56, 176, 344, 290, vertical=True, pitch=15, seed=42)
    stone_base(cv, 48, 280, 352, 300, seed=43)

    thatch_roof(cv, 14, 386, 70, 190, seed=44)

    round_window(cv, 112, 228, 22)
    lattice_window(cv, 258, 208, 312, 252, 3, 2)
    double_door(cv, 200, 214, 290, 50)

    # 晾药架：竹匾 + 木架
    cv.rect(16, 250, 100, 258, WOOD_D, 1.3)
    for px in (22, 92):
        cv.rect(px, 258, px + 6, 306, WOOD_DD, 1.2)
    for bx, col in ((24, (126, 168, 96)), (58, (176, 120, 150))):
        cv.ell(bx, 232, bx + 32, 252, col, 1.3)
        cv.ell(bx + 4, 236, bx + 28, 248, (226, 208, 150), 1.0)
    # 药臼
    cv.rect(118, 276, 152, 304, STONE, 1.3)
    cv.ell(116, 266, 154, 284, STONE_L, 1.3)
    cv.line([(136, 262), (150, 246)], WOOD_D, 2.4)
    return cv.finish()


def house_forge():
    """铁匠铺：左侧石砌 + 高砖烟囱，右侧敞棚，单坡屋顶。"""
    W, H = 460, 360
    cv = Cv(W, H)
    ground_shadow(cv, 230, 344, 215, 14)

    chimney(cv, 54, 26, 110, 180, smoke=True, seed=51)

    # 石砌主屋
    cv.rect(30, 160, 292, 330, STONE)
    rng = np.random.default_rng(52)
    for r in range(int((330 - 160) / 20)):
        yy = 160 + r * 20
        cv.line([(30, yy), (292, yy)], STONE_D, 1.0)
        off = 0 if r % 2 == 0 else 16
        x = 30 + off
        while x < 292:
            cv.line([(x, yy), (x, yy + 20)], STONE_D, 1.0)
            if rng.random() < 0.3:
                cv.d.rectangle([x * SS, yy * SS, min(292, x + 30) * SS, (yy + 20) * SS],
                               fill=STONE_L)
            x += 32
    cv.rect(30, 160, 292, 330, None, 1.6)

    # 拱门（炉口）
    cv.poly([(182, 330), (182, 236), (196, 208), (230, 196), (264, 208),
             (278, 236), (278, 330)], (44, 30, 24), 1.8)
    cv.blend([(188, 280), (272, 280), (272, 328), (188, 328)], (240, 140, 48, 170))
    cv.ell(206, 292, 254, 328, (255, 214, 120), 0)
    cv.ell(218, 302, 242, 324, (255, 244, 200), 0)

    # 右侧敞棚
    cv.rect(292, 200, 424, 330, (62, 46, 38), 1.4)
    cv.rect(292, 200, 424, 216, WOOD_D, 1.3)
    # 兵器架
    cv.rect(310, 236, 400, 244, WOOD, 1.2)
    for sx in (322, 344, 366, 388):
        cv.line([(sx, 244), (sx - 4, 208)], (176, 182, 190), 2.2)
    cv.line([(310, 268), (400, 268)], WOOD_D, 1.6)
    # 铁砧
    cv.rect(332, 296, 380, 330, WOOD_DD, 1.3)
    cv.poly([(326, 282), (388, 282), (376, 296), (340, 296)], (120, 126, 136), 1.3)
    cv.poly([(326, 282), (388, 282), (384, 276), (330, 276)], (176, 182, 192), 1.2)
    cv.poly([(326, 282), (310, 286), (326, 292)], (120, 126, 136), 1.2)
    for px in (296, 410):
        cv.rect(px, 196, px + 12, 332, WOOD_D, 1.3)

    # 单坡屋顶（左高右低）
    cv.poly([(10, 112), (436, 184), (436, 224), (10, 156)], (74, 62, 56), 1.6)
    for i in range(1, 26):
        t = i / 26.0
        x = 10 + (436 - 10) * t
        cv.line([(x, 114 + 72 * t), (x, 154 + 66 * t)], (52, 42, 38), 1.0)
    cv.poly([(10, 146), (436, 216), (436, 226), (10, 158)], (46, 38, 34), 1.2)
    return cv.finish()


def cottage_log():
    """民居：原木小屋，陡人字顶 + 圆窗 + 柴堆。"""
    W, H = 300, 260
    cv = Cv(W, H)
    ground_shadow(cv, 150, 244, 140, 13)

    plank_wall(cv, 44, 106, 256, 224, base=(176, 128, 84), dark=WOOD_DD,
               light=(206, 160, 112), vertical=False, pitch=17, seed=61)
    stone_base(cv, 36, 216, 264, 236, seed=62)
    gable_roof(cv, (150, 16), 18, 282, 112, (88, 72, 62), (124, 104, 90),
               (56, 44, 38), pitch=13)
    round_window(cv, 150, 74, 15)
    double_door(cv, 150, 150, 224, 46)
    lattice_window(cv, 62, 140, 104, 186, 2, 2)
    lattice_window(cv, 196, 140, 238, 186, 2, 2)

    # 柴堆
    for i in range(4):
        for j in range(3):
            cv.ell(252 + j * 13, 196 + i * 11, 266 + j * 13, 208 + i * 11,
                   (150, 106, 66), 1.0)
    return cv.finish()


def cottage_earth():
    """民居：夯土农舍 + 吊脚谷仓。"""
    W, H = 380, 260
    cv = Cv(W, H)
    ground_shadow(cv, 190, 244, 175, 13)

    # 谷仓（吊脚）
    cv.rect(272, 122, 364, 200, (186, 142, 92), 1.5)
    plank_wall(cv, 272, 122, 364, 200, base=(186, 142, 92), dark=WOOD_D,
               light=WOOD_L, vertical=True, pitch=14, seed=71)
    for px in (282, 346):
        cv.rect(px, 200, px + 8, 232, WOOD_DD, 1.2)
    cv.rect(292, 160, 344, 200, WOOD_D, 1.3)
    thatch_gable(cv, (318, 50), 252, 386, 130, seed=72)

    # 夯土主屋
    cv.rect(30, 124, 252, 226, EARTH)
    rng = np.random.default_rng(73)
    for r in range(6):
        yy = 124 + r * 17
        cv.line([(30, yy), (252, yy)], EARTH_D, 1.0)
    speckle(cv, 34, 128, 248, 222, 60, EARTH_L, 1.5, 4.0, 74)
    speckle(cv, 34, 128, 248, 222, 40, EARTH_D, 1.0, 3.0, 75)
    cv.rect(30, 124, 252, 226, None, 1.6)
    stone_base(cv, 22, 218, 260, 238, seed=76)
    thatch_gable(cv, (141, 36), 8, 274, 136, seed=77)

    double_door(cv, 190, 160, 226, 48)
    lattice_window(cv, 62, 152, 112, 194, 3, 2)
    lattice_window(cv, 218, 152, 246, 194, 2, 2)
    return cv.finish()


def cottage_loft():
    """民居：两层木构阁楼 + 露台晾衣。"""
    W, H = 320, 350
    cv = Cv(W, H)
    ground_shadow(cv, 160, 334, 150, 13)

    plank_wall(cv, 56, 112, 264, 212, base=(196, 150, 104), dark=WOOD_D,
               light=(222, 180, 132), vertical=False, pitch=16, seed=81)
    # 露台
    cv.rect(40, 186, 280, 200, WOOD, 1.4)
    for px in range(46, 280, 20):
        cv.line([(px, 200), (px, 232)], WOOD_DD, 1.5)
    cv.rect(40, 222, 280, 234, WOOD_D, 1.4)
    # 晾衣绳
    cv.line([(52, 178), (268, 186)], (120, 110, 100), 1.0)
    for cx, col, w in ((88, (206, 92, 84), 26), (132, (232, 226, 208), 22),
                       (176, (92, 128, 170), 28), (222, (226, 186, 96), 24)):
        cv.poly([(cx - w * 0.5, 181), (cx + w * 0.5, 183),
                 (cx + w * 0.5, 213), (cx - w * 0.5, 211)], col, 1.2)
    lattice_window(cv, 96, 130, 152, 172, 3, 2)
    lattice_window(cv, 168, 130, 224, 172, 3, 2)

    # 一层
    plank_wall(cv, 44, 232, 276, 322, base=(184, 136, 92), dark=WOOD_D,
               light=(212, 166, 118), vertical=True, pitch=15, seed=82)
    stone_base(cv, 36, 312, 284, 332, seed=83)
    double_door(cv, 160, 250, 322, 46)
    lattice_window(cv, 62, 256, 108, 300, 2, 2)
    lattice_window(cv, 212, 256, 258, 300, 2, 2)

    gable_roof(cv, (160, 14), 28, 292, 116, (92, 106, 122), (132, 148, 164),
               (56, 66, 80), pitch=13)
    return cv.finish()


def shed():
    """柴房：四柱敞棚，堆柴 + 农具。"""
    W, H = 280, 200
    cv = Cv(W, H)
    ground_shadow(cv, 140, 186, 132, 12)

    for px in (30, 236):
        cv.rect(px, 60, px + 12, 150, WOOD_DD, 1.3)
    cv.rect(30, 62, 250, 74, WOOD_D, 1.3)
    # 柴垛
    for i in range(5):
        for j in range(6):
            cv.ell(46 + j * 24, 108 + i * 13, 72 + j * 24, 122 + i * 13,
                   (154, 108, 66) if (i + j) % 2 else (176, 128, 80), 1.0)
    # 农具：锄 + 耙
    cv.line([(216, 176), (232, 96)], WOOD_D, 2.4)
    cv.poly([(226, 92), (246, 96), (244, 106), (224, 102)], (130, 136, 144), 1.2)
    cv.line([(248, 176), (256, 100)], WOOD_D, 2.4)
    for tx in (244, 252, 260, 268):
        cv.line([(tx, 100), (tx, 92)], (130, 136, 144), 1.6)
    cv.line([(240, 100), (272, 100)], (130, 136, 144), 2.0)

    # 单坡顶
    cv.poly([(10, 30), (270, 52), (270, 76), (10, 54)], (96, 80, 66), 1.6)
    for i in range(1, 20):
        t = i / 20.0
        x = 10 + 260 * t
        cv.line([(x, 32 + 22 * t), (x, 54 + 22 * t)], (66, 54, 44), 1.0)
    for px in (24, 244):
        cv.rect(px, 54, px + 12, 184, WOOD_D, 1.3)
    return cv.finish()


def gate_arch():
    """村口牌坊：两柱一枋，小瓦顶 + 匾额。"""
    W, H = 320, 330
    cv = Cv(W, H)
    ground_shadow(cv, 160, 316, 150, 12)

    for px in (58, 238):
        cv.rect(px, 96, px + 26, 306, STONE, 1.6)
        cv.rect(px - 8, 288, px + 34, 314, STONE_D, 1.5)
        cv.rect(px - 4, 96, px + 30, 112, STONE_L, 1.3)
    cv.rect(40, 118, 282, 142, (150, 100, 62), 1.5)
    cv.rect(46, 168, 276, 186, (150, 100, 62), 1.5)
    for px in (58, 238):
        cv.rect(px + 8, 142, px + 18, 168, WOOD_D, 1.2)
    cv.rect(112, 144, 208, 172, (88, 58, 38), 1.5)
    cv.text((160, 158), "梧桐村", 19, GOLD)
    tile_roof(cv, 18, 302, 52, 104, 34, ROOF_BLUE, ROOF_BLUE_L, (38, 50, 70),
              lift=16, rows=3, pitch=12)
    lantern(cv, 96, 214, 10)
    lantern(cv, 224, 214, 10)
    return cv.finish()


def notice_board():
    """告示牌：两根木柱 + 板 + 小瓦檐。"""
    W, H = 170, 180
    cv = Cv(W, H)
    ground_shadow(cv, 85, 168, 74, 10)
    for px in (26, 132):
        cv.rect(px, 40, px + 12, 168, WOOD_DD, 1.3)
    plank_wall(cv, 20, 52, 150, 140, base=(176, 130, 86), dark=WOOD_D,
               light=WOOD_L, vertical=False, pitch=15, seed=91)
    for (x0, y0, x1, y1, col) in ((30, 62, 74, 108, (240, 232, 208)),
                                  (80, 60, 116, 96, (232, 222, 196)),
                                  (94, 102, 140, 132, (244, 236, 214))):
        cv.rect(x0, y0, x1, y1, col, 1.0)
        for yy in range(int(y0) + 8, int(y1) - 4, 8):
            cv.line([(x0 + 5, yy), (x1 - 5, yy)], (150, 140, 120), 0.8)
    cv.poly([(8, 40), (162, 40), (150, 20), (20, 20)], (74, 62, 56), 1.5)
    cv.line([(20, 30), (150, 30)], (52, 42, 38), 1.0)
    return cv.finish()


def main():
    os.makedirs(OUT, exist_ok=True)
    jobs = {
        "house_head": house_head(),
        "house_inn": house_inn(),
        "house_yaopo": house_yaopo(),
        "house_forge": house_forge(),
        "cottage_log": cottage_log(),
        "cottage_earth": cottage_earth(),
        "cottage_loft": cottage_loft(),
        "shed": shed(),
        "gate_arch": gate_arch(),
        "notice_board": notice_board(),
    }
    for name, im in jobs.items():
        p = os.path.join(OUT, name + ".png")
        im.save(p)
        print("saved", p, im.size)


if __name__ == "__main__":
    main()
