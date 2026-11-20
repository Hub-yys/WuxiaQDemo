# 【已停用 · 勿运行】立绘头 + 程序化 Q 版躯干 —— 用户判决「还是一坨屎，继续」。
# 体型仍与 NPC 差一个媒介。保留仅供追溯；现役是 `hd_char_pixel.py`。
# ⚠️ 本文件会输出 768×960 / 1152×960，覆盖现役的 512×640 / 768×640 双表。

# -*- coding: utf-8 -*-
"""主角 2D HD 建模（第十版）：立绘真人头 + Q 版躯干。

为什么又换路线
--------------
第九版「浮雕改造立绘」保真度最高（每个像素都能追到画师），但用户判决仍是
「还是一坨屎」。回头看同屏截图，问题不在保真度，在**体型差一个体系**：

    NPC（阿禾/老铁/孙嫂/小二，128x160 帧）实测：
        内容 95~102 宽 x 154 高，宽高比 0.62~0.66
        头占全高约 40%，暗部（lum<70）占像素 47~59%
        大头 + 粗四肢 + 强描边 + 高饱和平涂 —— 一眼「游戏角色」

    第九版主角（浮雕，240 帧）：
        内容 157 宽 x 232 高，头只占 26%，5.8 头身写实半身像

写实 5.8 头身站在一群二头身 NPC 中间，不管怎么打磨都是「另一个人种」。
`docs/DESIGN.md:6` 也一直写着「Q版、大头身、粗描边、柔和渐变」。

这一版的分工：

    头 = 立绘本身（真人五官、发型、肤色，一个像素都不改，只加轻度浮雕）
    身 = 程序化 Q 版躯干（照 NPC 的比例与描边，颜色取自立绘分带中位色）

之前试过「贴立绘头到矢量身」被否，理由是风格断裂；那次失败的真实原因是
头缩到 118 高、身体是无描边的扁平矢量，线宽与明暗语言完全不同。
这一版身体也做成「有体积 + 统一描边」，并把头压到与身体同一线宽尺度。

度量依据（常量全部实测）
------------------------
立绘（400x500，先 _delean 扶正 3.8° 前倾）：
    y  60..100  发髻/发顶      w 29..55
    y 110..186  脸（肤色）     x 121..172，最宽 y142 w=50
    y 190..210  肩线张开       w 130..173
分带中位色：hair(47,37,32) face(224,192,160) scarf(48,64,96)
            chest(224,224,224) belt(96,96,112) skirt(192,192,192)
头模块取 y56..200 / x98..204（106x144），含发髻到肩线。

输出契约（不可改）
------------------
godot/assets/char/player_shenqingya.png      768x960  4 列 x 4 行，单帧 192x240
godot/assets/char/player_shenqingya_run.png  1152x960 6 列 x 4 行，单帧 192x240
行序 down / left / right / up；帧底不烘焙阴影（阴影由 player.gd 的 Shadow 节点画）。
player.gd:20 `LEGACY_FRAME_H := 160.0` 会把屏幕帧高钉死 160px。

用法
----
    python hd_char_chibihead.py --preview   # 只出对照图，不写表
    python hd_char_chibihead.py             # 出双表到 godot/assets/char/
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PORTRAIT = os.path.join(APP, "godot", "assets", "portrait", "shenqingya.png")
OUT_DIR = os.path.join(APP, "godot", "assets", "char")

# ---- 输出契约 ----
FW, FH = 192, 240
COLS, ROWS = 4, 4
RUN_COLS = 6
DIRS = ("down", "left", "right", "up")
SS = 4

# ---- 帧坐标布局（y 向下）----
TOP_Y = 6.0
FOOT_Y = 232.0
CONTENT_H = FOOT_Y - TOP_Y          # 226

HEAD_FRAC = 0.54                    # 头高 = 内容高（NPC 实测 0.52~0.56）
# ★ 立绘头是 106×144 的竖长脸，Q 版 NPC 的头几乎是方的（宽高比 0.95~1.10）。
#   不拉伸时同 160px 显示下主角内容只有 66px 宽，NPC 是 117~128px —— 差近一倍。
HEAD_X_STRETCH = 1.34
SHOULDER_OVERLAP = 0.10             # 头底与肩线重叠比例（避免脖子断开）
BODY_W_RATIO = 1.06                 # 躯干最宽 / 头宽（NPC 实测 0.95~1.05）
# ★ 躯干画布的宽度倍数。draw_body 的 hw 是**躯干半宽**，袖子挂在 ±0.90·hw 之外。
#   画布 = 头宽×BODY_W_RATIO×BODY_SPAN，其中躯干占中间 1/BODY_SPAN。
#   取 1.55：躯干占 65%，两侧各留 17% 放袖子（袖外缘 0.90+0.245=1.145 → 需 ≥1.15）。
BODY_SPAN = 1.55

# ---- 头部模块（立绘，扶正后裁切）----
P_HEAD_X0, P_HEAD_X1 = 98.0, 204.0
P_HEAD_Y0, P_HEAD_Y1 = 56.0, 200.0
P_AXIS_X = 138.0
P_LEAN_SLOPE = -0.0676
P_LEAN_INTERCEPT = 150.22

# ---- 配色（立绘分带中位色，0..1）----
# ★ 白袍不是纯白：NPC 平均亮度 72~93，纯白袍在场景里是全场最亮的一块，
#   会把视线从脸上拽走。压到 0.80 一档（立绘白袍实测中位 #D8D8D8 = 0.847）。
C_ROBE = (0.800, 0.812, 0.827)
C_ROBE_D = (0.545, 0.575, 0.622)
C_ROBE_L = (0.918, 0.926, 0.936)
C_SCARF = (0.180, 0.243, 0.372)
C_SCARF_L = (0.286, 0.372, 0.516)
C_SCARF_D = (0.098, 0.140, 0.230)
C_BELT = (0.372, 0.376, 0.438)
C_BELT_L = (0.520, 0.524, 0.588)
C_TRIM = (0.230, 0.505, 0.690)
C_TRIM_L = (0.405, 0.685, 0.855)
C_SKIN = (0.878, 0.753, 0.627)
C_PANTS = (0.216, 0.250, 0.342)
C_BOOT = (0.232, 0.202, 0.176)
C_BOOT_L = (0.356, 0.318, 0.278)
INK = (0.072, 0.068, 0.098)

OUTLINE_FRAME_PX = 1.5              # 帧坐标下的描边宽度（屏幕 1.0px）


# ============================================================== 工具
def px(v):
    return int(round(v * SS))


def rgb(c, a=255):
    return (int(round(c[0] * 255)), int(round(c[1] * 255)), int(round(c[2] * 255)), a)


def mix(a, b, t):
    t = min(1.0, max(0.0, t))
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def shade(c, k, lift=0.0):
    return tuple(min(1.0, max(0.0, v * k + lift)) for v in c)


# ============================================================== 立绘头
_CACHE = {}


def _delean(im):
    """逐行水平错切，把立绘 3.8° 前倾扶正（斜率由逐行质心拟合得出）。"""
    src = np.asarray(im)
    H, W = src.shape[:2]
    out = np.zeros_like(src)
    for y in range(H):
        c = P_LEAN_SLOPE * y + P_LEAN_INTERCEPT
        dx = int(round(P_AXIS_X - c))
        if dx == 0:
            out[y] = src[y]
        elif dx > 0:
            out[y, dx:] = src[y, :W - dx]
        else:
            out[y, :W + dx] = src[y, -dx:]
    return Image.fromarray(out, "RGBA")


def _relief(im, key=(-0.42, 0.66, 0.62), amb=0.56, dkey=0.52, dfil=0.12,
            rim_k=0.20, k=1.8, bulge=1.05):
    """把 alpha 当高度场压一遍光照 —— 只加强体积，不改颜色。"""
    a = np.asarray(im).astype(np.float64) / 255.0
    rgb_ = a[:, :, :3]
    al = a[:, :, 3]
    m = Image.fromarray((np.clip(al, 0, 1) * 255).astype(np.uint8))
    dist = np.zeros_like(al)
    cur = m
    for _ in range(20):
        cur = cur.filter(ImageFilter.MinFilter(3))
        dist += np.asarray(cur).astype(np.float64) / 255.0
    dist /= 20.0

    h, w = al.shape
    hh = dist ** 0.62 * k
    if bulge > 0.0:
        ys, xs = np.mgrid[0:h, 0:w]
        r = max(1.0, min(h, w) * 0.5) * 0.94
        nx = (xs - w * 0.5) / r
        ny = (ys - h * 0.52) / r
        sph = np.sqrt(np.clip(1.0 - nx * nx - ny * ny, 0.0, 1.0))
        hh = hh + sph * bulge
    gy, gx = np.gradient(hh)
    nx, ny, nz = -gx, -gy, np.ones_like(hh)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx, ny, nz = nx / ln, ny / ln, nz / ln
    L = np.array(key, dtype=np.float64)
    L /= np.linalg.norm(L)
    dk = np.clip(nx * L[0] + ny * L[1] + nz * L[2], 0.0, 1.0)
    F = np.array((0.60, -0.32, 0.73), dtype=np.float64)
    F /= np.linalg.norm(F)
    df = np.clip(nx * F[0] + ny * F[1] + nz * F[2], 0.0, 1.0)
    rim = np.clip(1.0 - nz, 0.0, 1.0) ** 2.2 * rim_k
    lum = amb + dkey * dk + dfil * df
    rgb_ = rgb_ * (lum + rim)[:, :, None]
    out = np.concatenate([np.clip(rgb_, 0, 1), al[:, :, None]], axis=2)
    return Image.fromarray((out * 255).astype(np.uint8), "RGBA")


def head_src():
    """立绘头模块（缓存）：扶正 → 裁头 → 轻度浮雕。"""
    if "head" in _CACHE:
        return _CACHE["head"]
    im = Image.open(PORTRAIT).convert("RGBA")
    im = _delean(im)
    # ⚠ 这里用的是**立绘源像素坐标**（400x500），不是超采样画布坐标，不能乘 SS。
    head = im.crop((int(P_HEAD_X0), int(P_HEAD_Y0), int(P_HEAD_X1), int(P_HEAD_Y1)))
    head = _relief(head)
    _CACHE["head"] = head
    return head


def head_box():
    """头模块在帧坐标下的 (w, h)。宽度含 HEAD_X_STRETCH 横向拉伸。"""
    src = head_src()
    hh = CONTENT_H * HEAD_FRAC
    return src.size[0] * (hh / src.size[1]) * HEAD_X_STRETCH, hh


# ============================================================== Q 版躯干
def _half_w(t):
    """躯干逐行半宽（1.0 = 最宽处），t=0 是肩线、t=1 是衣摆。

    照 NPC 剪影实测：阿禾内容 95x154，肩线处就已经接近最宽，
    往下只微微张开一点，**绝不超过头宽**。之前做成 0.62→1.00 的 A 字，
    结果是「一盏灯罩」—— 比头还宽一大圈，读作裙子而不是袍子。
    """
    if t < 0.10:
        return 0.86 + (0.96 - 0.86) * (t / 0.10)
    if t < 0.55:
        return 0.96 + (0.90 - 0.96) * ((t - 0.10) / 0.45)
    if t < 0.62:
        return 0.90 + (0.99 - 0.90) * ((t - 0.55) / 0.07) ** 1.10
    # ★ 下摆必须收：等宽直筒在 160px 下是一个白方块，没有垂坠感。
    return 0.99 - 0.13 * ((t - 0.62) / 0.38) ** 1.30


def draw_body(w, h, leg_l=0.0, leg_r=0.0, lift_l=0.0, lift_r=0.0,
              bob=0.0, arm_l=0.0, arm_r=0.0, back=False, side=False):
    """Q 版躯干（超采样画布尺寸）。y=0 是肩线，y=h 是脚底。

    层序：腿/靴 → 白袍 → 宽袖 → 围巾 → 交领 → 腰带 → 衣摆压边 → 手。

    ★ 全部用 numpy 遮罩逐像素上色，不用「逐列 d.line 铺色」。
      逐列铺色的列间距 = 部件宽度/采样数，在 4~6× 超采样画布上是 8~10px，
      而线宽只有 1px —— 相邻列之间全是空隙，渲染出来天然是条纹纱裙。
      改成遮罩后每个像素只被算一次，绝无缝隙。
    """
    Wd, Hd = int(w), int(h)
    cx = Wd * 0.5
    # ★ hw 是「躯干半宽」，不是画布半宽。画布比躯干宽 BODY_SPAN 倍，
    #   否则垂在身侧的袖子会被画布边缘裁掉 —— 此前正是这个裁剪让袖子消失、
    #   身体读作一件白围裙。
    hw = Wd * 0.5 / BODY_SPAN

    Y, X = np.mgrid[0:Hd, 0:Wd]
    Y = Y.astype(np.float64)
    X = X.astype(np.float64)
    buf = np.zeros((Hd, Wd, 3), np.float64)
    al = np.zeros((Hd, Wd), np.float64)

    def put(mask, color, lum=None):
        """mask 内写颜色；lum 是逐像素亮度系数（0~1.4），乘到颜色上。"""
        if not mask.any():
            return
        c = np.asarray(color, np.float64)[None, None, :]
        if lum is None:
            arr = np.broadcast_to(c, (Hd, Wd, 3))
        else:
            arr = c * lum[:, :, None]
        buf[mask] = np.clip(arr[mask], 0.0, 1.0)
        al[mask] = 1.0

    def cyl_lum(u, sgn=1.0, lo=0.62, hi=1.14):
        """柱面明暗：u 是横向归一坐标 -1..1。返回亮度系数。"""
        return lo + (hi - lo) * np.clip(1.0 - 0.62 * u * u, 0.0, 1.0)

    hem_y = Hd * 0.60
    waist_y = Hd * 0.40
    boot_top = Hd * 0.82
    bh = Hd * 0.070

    # ---------------------------------------------------------------- 腿
    # ★ 每条腿用自己的摆量与抬脚量（左右相差 π）。
    #   抬脚 = 整只脚在屏幕上抬高，这是「在走」与「在滑」的唯一区别。
    legs = []
    for i, sgn in enumerate((-1, 1)):
        lg = leg_l if sgn < 0 else leg_r
        lo = lift_l if sgn < 0 else lift_r
        # ★ 正视/背视只保留抬脚；前后平移只在侧视做。
        #   否则 ±0.050·Wd 的摆幅会把 ±0.150·T 的基准间距吃掉，两腿叠成一条。
        lx = cx + sgn * Wd * 0.168 / BODY_SPAN + (lg * Wd * 0.050 if side else 0.0)
        lw = Wd * 0.094 / BODY_SPAN
        lift_px = lo * Hd * 0.075
        lt = Hd * 0.50 - lift_px
        m = (X >= lx - lw) & (X <= lx + lw) & (Y >= lt) & (Y <= boot_top + Hd * 0.02 - lift_px)
        put(m, C_PANTS, cyl_lum((X - lx) / max(1.0, lw)))
        legs.append((lx, lw, lg, lo))

    # ---------------------------------------------------------------- 靴
    for sgn in (-1, 1):
        lg = leg_l if sgn < 0 else leg_r
        lo = lift_l if sgn < 0 else lift_r
        lx = cx + sgn * Wd * 0.168 / BODY_SPAN + (lg * Wd * 0.050 if side else 0.0)
        bw = Wd * 0.106 / BODY_SPAN
        lift_px = lo * Hd * 0.075
        bt = boot_top - lift_px
        m = (X >= lx - bw) & (X <= lx + bw) & (Y >= bt) & (Y <= Hd * 0.995 - lift_px)
        put(m, C_BOOT, cyl_lum((X - lx) / max(1.0, bw), lo=0.78, hi=1.10))
        m2 = m & (Y <= bt + Hd * 0.035)
        put(m2, C_BOOT_L)
        m3 = m & (Y >= Hd * 0.975 - lift_px)
        put(m3, shade(C_BOOT, 0.70))

    # ---------------------------------------------------------------- 白袍
    tt = np.clip(Y / max(1.0, hem_y), 0.0, 1.0)
    # _half_w 是分段函数，按行向量化
    hwf = np.array([_half_w(float(v)) for v in tt[:, 0]])[:, None] * np.ones((1, Wd))
    hwr = hw * hwf
    U = np.divide(X - cx, np.maximum(hwr, 1e-6))
    robe = (Y <= hem_y) & (np.abs(U) <= 1.0)
    fold = (0.5 + 0.5 * np.sin(U * math.pi * 3.2 + 0.45)) ** 2.2
    cylm = np.clip(1.0 - 0.66 * U * U, 0.0, 1.0)
    lum = 0.58 + 0.50 * fold * (0.42 + 0.58 * cylm)
    lum = lum * (1.0 - 0.20 * tt)
    lum = np.clip((lum - 0.56) / 0.56, 0.0, 1.0)
    c_lo = np.asarray(C_ROBE_D, np.float64)[None, None, :]
    c_hi = np.asarray(C_ROBE_L, np.float64)[None, None, :]
    robe_rgb = c_lo + (c_hi - c_lo) * lum[:, :, None]
    buf[robe] = np.clip(robe_rgb[robe], 0.0, 1.0)
    al[robe] = 1.0

    # 袍摆下缘：暗一档的袍色 + 一道极窄亮蓝。
    # ⚠ 整条亮蓝压边在 160px 下是一条抢视线的亮横杠（NPC 没人这么画）。
    trim = robe & (Y >= hem_y * 0.975)
    put(trim, shade(C_ROBE_D, 0.82))
    trim2 = robe & (Y >= hem_y * 0.990)
    put(trim2, C_TRIM)

    # ---------------------------------------------------------------- 宽袖
    # ⚠ 三条实测教训：
    #    1) 不能用斜多边形：斜边在 160px 下读作「折纸翅膀」。逐行算宽度才是圆筒。
    #    2) 白袖配白袍会**完全融掉**，160px 下整条手臂消失、身体读作围裙。
    #       NPC（阿禾红夹克 / 老铁棕皮甲）都有强色块，袖子必须用深蓝主色。
    #    3) 袖中心在 ±0.90·hw，半径 0.20·hw —— 必须靠到躯干外侧，
    #       否则整条袖被躯干盖住，只露一条边。
    sleeve_top = Hd * 0.010
    # ★ 袖口必须明显高于袍摆最宽处。原来 sleeve_bot = waist_y + bh*1.55
    #   与袍摆最宽基本同高，袖/袍/摆连成一条水平带 → 整个人读作一件披风。
    sleeve_bot = waist_y + bh * 1.05
    for sgn in (-1, 1):
        sw = (arm_l if sgn < 0 else arm_r) * 0.16
        tv = np.clip((Y - sleeve_top) / max(1.0, sleeve_bot - sleeve_top), 0.0, 1.0)
        # ★ 袖中心从躯干内部（0.62·hw）滑到身侧外（0.88·hw）。
        #   上端插进躯干 → 与肩线连成一体，不留透明缝；下端垂出去 → 剪影有手臂。
        sxc = cx + sgn * hw * (0.62 + 0.26 * tv) + sw * hw * 0.09
        rr = np.where(tv < 0.16, 0.252 - 0.046 * (tv / 0.16),
                      np.where(tv < 0.72, 0.206 - 0.030 * ((tv - 0.16) / 0.56),
                               0.176 + 0.020 * ((tv - 0.72) / 0.28)))
        rr = rr * hw
        US = np.divide(X - sxc, np.maximum(rr, 1e-6))
        sm = (Y >= sleeve_top) & (Y <= sleeve_bot) & (np.abs(US) <= 1.0)
        slum = cyl_lum(US, lo=0.58, hi=1.22)
        # ★ 整条深蓝：白袖与白袍同色相邻会合成一整块白矩形，读不出手臂。
        #   立绘的小臂本来就是深蓝护臂（中位色 #374254），深蓝才是原设计。
        lower = tv > 0.78
        base = np.where(lower[:, :, None], np.asarray(C_ROBE, np.float64)[None, None, :],
                        np.asarray(C_SCARF, np.float64)[None, None, :])
        srgb = base * slum[:, :, None]
        buf[sm] = np.clip(srgb[sm], 0.0, 1.0)
        al[sm] = 1.0
        # ★ 内缘暗缝：把袖子从「袍子两侧的深蓝拼布」切成「一条独立的手臂」。
        #   外缘有整体描边，内缘没有，所以必须自己画一道暗线。
        seam = sm & (np.abs(US - 1.0) <= 0.14) & ~lower
        put(seam, shade(C_SCARF_D, 0.72))
        # 袖口：深蓝一道 + 亮蓝细线
        cuff = sm & (Y >= sleeve_bot - Hd * 0.022)
        put(cuff, C_SCARF_D)
        cuff2 = sm & (Y >= sleeve_bot - Hd * 0.034) & (Y < sleeve_bot - Hd * 0.022)
        put(cuff2, C_TRIM)

    # ---------------------------------------------------------------- 围巾领
    # ★ 背视没有交领 V、也没有正面的 V 形垂尾，只有一整块盖在后颈/上背的披肩。
    if back:
        sc_t = Hd * 0.000
        sc_b = Hd * 0.150
        tv2 = np.clip((Y - sc_t) / max(1.0, sc_b - sc_t), 0.0, 1.0)
        hwsc = hw * (0.62 + 0.10 * tv2)
        scm = (Y >= sc_t) & (Y <= sc_b) & (np.abs(X - cx) <= hwsc)
        put(scm, C_SCARF, cyl_lum(np.divide(X - cx, np.maximum(hwsc, 1e-6)), lo=0.66, hi=1.10))
        put(scm & (Y <= sc_t + (sc_b - sc_t) * 0.26), C_SCARF_L)
    sc_t = Hd * 0.000
    sc_b = Hd * 0.100
    wt = hw * 0.50
    wb = hw * 0.44
    tv2 = np.clip((Y - sc_t) / max(1.0, sc_b - sc_t), 0.0, 1.0)
    hwsc = wt + (wb - wt) * tv2
    # 下沿做成 V：中间低、两侧高（0.30·Hd 的落差），读作系在胸前的围巾而不是横披肩
    vdrop = (1.0 - np.clip(np.abs(X - cx) / np.maximum(hwsc, 1e-6), 0.0, 1.0)) * Hd * 0.030
    scm = (Y >= sc_t) & (Y <= sc_b + vdrop) & (np.abs(X - cx) <= hwsc)
    put(scm, C_SCARF, cyl_lum(np.divide(X - cx, np.maximum(hwsc, 1e-6)), lo=0.72, hi=1.16))
    # 围巾上沿高光
    put(scm & (Y <= sc_t + (sc_b - sc_t) * 0.30), C_SCARF_L)
    # 前垂的两条围巾尾（背视没有）
    for sgn in ((-1, 1) if not back else ()):
        x0 = cx + sgn * hw * 0.28
        tv3 = np.clip((Y - sc_b) / max(1.0, Hd * 0.070), 0.0, 1.0)
        wd = hw * (0.075 - 0.020 * tv3)
        tm = (Y >= sc_b - Hd * 0.005) & (Y <= sc_b + Hd * 0.065) & (np.abs(X - x0) <= wd)
        put(tm, C_SCARF_D)

    # ---------------------------------------------------------------- 交领 V（背视没有）
    for sgn in ((-1, 1) if not back else ()):
        x0 = cx + sgn * hw * 0.36
        y0 = sc_b - Hd * 0.010
        x1 = cx + sgn * hw * 0.055
        y1 = waist_y
        vx, vy = x1 - x0, y1 - y0
        L2 = max(1e-6, vx * vx + vy * vy)
        tproj = np.clip(((X - x0) * vx + (Y - y0) * vy) / L2, 0.0, 1.0)
        dx = X - (x0 + tproj * vx)
        dy = Y - (y0 + tproj * vy)
        wdt = max(1.5, Wd * 0.026 / BODY_SPAN)
        vm = (dx * dx + dy * dy) <= wdt * wdt
        put(vm, C_TRIM)
    if not back:
        put((np.abs(X - cx) <= max(1.0, Wd * 0.010 / BODY_SPAN)) & (Y >= sc_b) & (Y <= waist_y),
            C_TRIM_L)

    # ---------------------------------------------------------------- 腰带 + 银扣
    # ★ 腰带不能比袍身宽：超出部分在 160px 下是两条戳出剪影的亮横杠。
    bw2 = hw * 0.56
    bm = (Y >= waist_y) & (Y <= waist_y + bh) & (np.abs(X - cx) <= bw2)
    put(bm, C_BELT, cyl_lum(np.divide(X - cx, np.maximum(bw2, 1e-6)), lo=0.72, hi=1.06))
    put(bm & (Y <= waist_y + bh * 0.28), C_BELT_L)
    if not back:
        bx = hw * 0.105
        km = (Y >= waist_y + bh * 0.10) & (Y <= waist_y + bh * 0.94) & (np.abs(X - cx) <= bx)
        put(km, (0.800, 0.816, 0.847))
        put(km & (Y <= waist_y + bh * 0.40), (0.941, 0.949, 0.973))
        put(km & (np.abs(Y - (waist_y + bh * 0.52)) <= max(1.0, Hd * 0.006)),
            (0.588, 0.612, 0.659))

    # ---------------------------------------------------------------- 手
    for sgn in (-1, 1):
        # ★ 手要接在袖口正下方（袖下端中心 ≈0.88·hw、底 ≈waist_y+bh*1.55）。
        #   悬在腰侧会读作两颗肉色圆球。
        # ★ 手要「从袖口里露出来」：圆心贴到袖口下沿（sleeve_bot = waist_y + bh*1.55），
        #   半径小于袖口半宽、用暗一档的肤色 —— 否则是两颗悬空肉球。
        hx = cx + sgn * hw * 0.86
        hy = waist_y + bh * 1.20
        r = Wd * 0.042 / BODY_SPAN
        hm = (((X - hx) / r) ** 2 + ((Y - hy) / max(1e-6, r * 1.15)) ** 2) <= 1.0
        put(hm, shade(C_SKIN, 0.88), cyl_lum(np.divide(X - hx, max(1e-6, r)), lo=0.88, hi=1.10))

    # ★ 重心上下：整身按 bob 平移（正数向上）。走路没有起伏就读作「贴图在滑」。
    if abs(bob) > 1e-6:
        sh = int(round(bob * Hd))
        if sh > 0:
            buf[sh:] = buf[:-sh]
            al[sh:] = al[:-sh]
            buf[:sh] = 0.0
            al[:sh] = 0.0
        elif sh < 0:
            sh = -sh
            buf[:-sh] = buf[sh:]
            al[:-sh] = al[sh:]
            buf[-sh:] = 0.0
            al[-sh:] = 0.0

    out = np.zeros((Hd, Wd, 4), np.uint8)
    out[:, :, :3] = np.clip(buf * 255.0, 0, 255).astype(np.uint8)
    out[:, :, 3] = np.clip(al * 255.0, 0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


# ============================================================== 合成
def _mirror(im):
    return im.transpose(Image.FLIP_LEFT_RIGHT)


def _thick_outline(im, ink_px, color=INK, mixr=0.88):
    a = np.asarray(im).astype(np.float64) / 255.0
    rgb_, al = a[:, :, :3].copy(), a[:, :, 3]
    m = Image.fromarray(np.clip(al * 255, 0, 255).astype(np.uint8), "L")
    outer = np.asarray(m.filter(ImageFilter.MaxFilter(ink_px * 2 + 1))) > 128
    inner = np.asarray(m.filter(ImageFilter.MinFilter(ink_px * 2 + 1))) > 128
    ring = outer & (~inner)
    ring &= (al > 0.02) | outer
    oc = np.array(color, dtype=np.float64)
    for i in range(3):
        rgb_[:, :, i] = np.where(ring, rgb_[:, :, i] * (1.0 - mixr) + oc[i] * mixr, rgb_[:, :, i])
    al = np.where(ring, 1.0, al)
    out = np.concatenate([np.clip(rgb_, 0, 1), np.clip(al, 0, 1)[:, :, None]], axis=2)
    return Image.fromarray((out * 255).astype(np.uint8), "RGBA")


# ★ 姿态表必须是显式的，不能用 sin(phase) 生成 ——
#   phase 取 0/π/2/π/3π/2 时 sin 是 0/1/0/-1，第 0 帧与第 2 帧位移都是 0，
#   两帧逐像素完全相同，播起来就是「左右晃两下」。
#   元组 = (leg_l, leg_r, lift_l, lift_r, bob, arm_l, arm_r)
#   leg_* ∈ [-1, 1] 前后摆；lift_* ∈ [0, 1] 抬脚；bob 是重心高低；arm_* 与同侧腿反相
_WALK = [
    (0.95, -0.95, 0.00, 0.30, -0.008, -0.85, 0.85),   # 左脚落地、右脚在后抬起
    (0.10, -0.10, 0.00, 0.00, 0.014, -0.10, 0.10),    # 过渡：双腿并拢、重心最高
    (-0.95, 0.95, 0.30, 0.00, -0.008, 0.85, -0.85),   # 右脚落地
    (-0.10, 0.10, 0.00, 0.00, 0.014, 0.10, -0.10),
]
_RUN = [
    (1.00, -1.00, 0.00, 0.55, -0.030, -1.10, 1.10),   # 蹬地
    (0.45, -0.45, 0.10, 0.85, 0.020, -0.55, 0.55),    # 腾空前
    (-0.20, 0.20, 0.45, 0.45, 0.042, 0.20, -0.20),    # 腾空
    (-1.00, 1.00, 0.55, 0.00, -0.030, 1.10, -1.10),   # 另一只脚蹬地
    (-0.45, 0.45, 0.85, 0.10, 0.020, 0.55, -0.55),
    (0.20, -0.20, 0.45, 0.45, 0.042, -0.20, 0.20),
]


def draw_char(direction, frame, anim="walk"):
    table = _WALK if anim == "walk" else _RUN
    leg_l, leg_r, lift_l, lift_r, bob, arm_l, arm_r = table[frame % len(table)]
    phase = 0.0

    hw, hh = head_box()
    shoulder_y = TOP_Y + hh * (1.0 - SHOULDER_OVERLAP)
    body_h = FOOT_Y - shoulder_y

    head = head_src().resize((px(hw), px(hh)), Image.LANCZOS)
    # 躯干总宽 = 头宽 × BODY_W_RATIO；画布再宽 BODY_SPAN 倍以容纳两侧垂袖
    body = draw_body(px(hw * BODY_W_RATIO * BODY_SPAN), px(body_h),
                     leg_l=leg_l, leg_r=leg_r, lift_l=lift_l, lift_r=lift_r,
                     bob=bob, arm_l=arm_l, arm_r=arm_r,
                     back=(direction == "up"),
                     side=(direction in ("left", "right")))

    canvas = Image.new("RGBA", (px(FW), px(FH)), (0, 0, 0, 0))
    canvas.alpha_composite(body, (int(round(px(FW) * 0.5 - body.size[0] * 0.5)),
                                  int(round(px(shoulder_y)))))
    if direction == "right":
        head = _mirror(head)
    elif direction == "up":
        head = head_src().resize((px(hw), px(hh)), Image.LANCZOS)
        head = _mirror(head)
    canvas.alpha_composite(head, (int(round(px(FW) * 0.5 - head.size[0] * 0.5)),
                                  int(round(px(TOP_Y)))))

    if direction in ("left", "right"):
        k = 0.88
        nw = max(1, int(round(canvas.size[0] * k)))
        canvas = canvas.resize((nw, canvas.size[1]), Image.LANCZOS)
        pad = Image.new("RGBA", (px(FW), px(FH)), (0, 0, 0, 0))
        pad.alpha_composite(canvas, ((px(FW) - nw) // 2, 0))
        canvas = pad

    canvas = _thick_outline(canvas, px(OUTLINE_FRAME_PX), INK, 0.88)
    return canvas.resize((FW, FH), Image.LANCZOS)


# ============================================================== 出表 / 预览
def _sheet(anim, cols):
    sheet = Image.new("RGBA", (FW * cols, FH * len(DIRS)), (0, 0, 0, 0))
    for r, dname in enumerate(DIRS):
        for c in range(cols):
            sheet.alpha_composite(draw_char(dname, c, anim=anim), (c * FW, r * FH))
    return sheet


def build_sheet():
    return _sheet("walk", COLS)


def build_run_sheet():
    return _sheet("run", RUN_COLS)


def _to160(im):
    bb = im.getbbox()
    im = im.crop(bb)
    k = 160.0 / im.size[1]
    return im.resize((max(1, int(round(im.size[0] * k))), 160), Image.LANCZOS)


def preview():
    tiles = [(dname, draw_char(dname, 0)) for dname in DIRS]
    Z = 4
    pad = 12
    W = len(tiles) * (FW * Z + pad) + pad
    out = Image.new("RGB", (W, FH * Z + pad * 2 + 20), (232, 236, 242))
    dr = ImageDraw.Draw(out)
    x = pad
    for lab, im in tiles:
        out.paste(Image.alpha_composite(Image.new("RGBA", im.size, (232, 236, 242, 255)),
                                        im).convert("RGB")
                  .resize((im.size[0] * Z, im.size[1] * Z), Image.NEAREST), (x, pad + 16))
        dr.text((x, pad), lab, fill=(20, 20, 30))
        x += FW * Z + pad
    p1 = os.path.join(APP, "_chibihead_preview.png")
    out.save(p1)
    print("saved", p1, out.size)

    panels = [("player", _to160(draw_char("down", 0)))]
    for nm in ("npc_ahe", "npc_laotie", "npc_sunsao"):
        fp = os.path.join(APP, "godot", "assets", "char", nm + ".png")
        if not os.path.exists(fp):
            continue
        s = Image.open(fp).convert("RGBA")
        fw, fh = s.size[0] // 4, s.size[1] // 4
        panels.append((nm.replace("npc_", ""), _to160(s.crop((0, 0, fw, fh)))))
    Z2 = 5
    pad2 = 14
    W2 = sum(pp.size[0] * Z2 for _, pp in panels) + pad2 * (len(panels) + 1)
    out2 = Image.new("RGB", (W2, 160 * Z2 + pad2 * 2 + 22), (150, 158, 150))
    dr2 = ImageDraw.Draw(out2)
    x = pad2
    for lab, pp in panels:
        bg = Image.new("RGBA", pp.size, (150, 158, 150, 255))
        out2.paste(Image.alpha_composite(bg, pp).convert("RGB")
                   .resize((pp.size[0] * Z2, pp.size[1] * Z2), Image.NEAREST), (x, pad2 + 18))
        dr2.text((x, pad2), lab, fill=(20, 20, 30))
        x += pp.size[0] * Z2 + pad2
    p2 = os.path.join(APP, "_chibihead_vs_npc.png")
    out2.save(p2)
    print("saved", p2, out2.size)


def main(argv):
    if "--preview" in argv:
        preview()
        return 0
    sh = build_sheet()
    sh.save(os.path.join(OUT_DIR, "player_shenqingya.png"))
    print("saved player_shenqingya.png", sh.size)
    rn = build_run_sheet()
    rn.save(os.path.join(OUT_DIR, "player_shenqingya_run.png"))
    print("saved player_shenqingya_run.png", rn.size)
    print("down frame bbox=", draw_char("down", 0).getbbox())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
