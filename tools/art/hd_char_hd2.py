# -*- coding: utf-8 -*-
# 【已停用 · 勿运行】这不是现役产线。现役是 `tools/art/hd_char_chibihead.py`
#   （立绘头 + 程序化 Q 版躯干，见 docs/DEVELOPMENT_LOG.md 第五之十二节）。
#   本文件保留仅供追溯：跑它会把 godot/assets/char/player_shenqingya*.png 覆盖成旧版。
# 【已停用 · 勿运行】三维 + 立绘当贴图（第六/七/八版）
# 用户判决原话：「这做的完全像个纸片人」「还是不行，继续」。
# 技术成立（体积、投影阴影、圆柱包裹都实现了），但**产出的仍是「我画的形状」**：
# 三维几何是我建的、五官是我摆的、风格化后处理是在我画的东西上加描边。
# ★ 现役产线是 `hd_char_chibihead.py`（浮雕改造立绘：画面=立绘本身 + 高度场光照 + 描边）。
# 直接运行本文件会用旧造型覆盖 `godot/assets/char/player_shenqingya*.png`，**不要跑**。
# 保留原因：内部的光栅化器 / 去光照 / SSAO / shadow map / 圆柱包裹 UV 仍是可复用的实现参考。

"""主角 2D HD 模型（第六版）：照 400x500 高清立绘重建三维几何。

为什么另起一个文件
------------------
前面几版（`hdq_upscale` / `hd_char_src` / `hd_char_hd` / `hd_char_chibi` /
`hd_char_trace` / `hd_char_model`）全部照 **20x31 原版像素小人**（青蓝袍、
2.36 头身 Q 版）来做。用户的两次判决原话：

    「跟原主角也不像啊」
    「货不对版，这个跟那张高清图片哪有一点相似了，唯一相似就是被你放大的游戏原版像素」
    「一让你做2D HD的模型 你就做的一坨屎一样」

造型基准只有一个：`godot/assets/portrait/shenqingya.png`（400x500）。
它是**写实成人比例的半身像**：白袍 + 深蓝围巾披肩 + 深蓝宽袖 + 银色机关
腰扣 + 垂下的灰带 + 长发中分高马尾 + 头顶小发髻（银箍）。

立绘实测地标（source px，见 `_por_measure*.py`）
------------------------------------------------
    发顶 y=60   颅顶 y≈75   下巴 y≈170   肩线 y≈203   腰/银扣 y≈281
    上身衣摆 y≈434（往下淡出）   脸轴 x=146   头最宽 83px(y=137)
    肩线宽 178px(y=203)   最宽 260px(y=299，宽袖外张)

比例换算：头高（发顶→下巴）= 110px；若按 **5.8 头身**，则 1 源像素 =
0.172/110 = 0.001564 身高单位。据此：肩线在 0.790、腰在 0.640、白袍
下摆 0.415（大腿中部）、内衬长裙到 0.150（小腿）。**不是 Q 版**。

设计取舍
--------
立绘只到膝上就淡出，没有腿脚。为了站起来走，本模型加了一条**深蓝内衬
长裙**（腰 → 小腿），把腿盖住只露靴尖 —— 既符合武侠长袍，也避免"两根
细黑柱子"的下半身。上半身严格照立绘：白袍交领 + 深蓝围巾披肩 + 深蓝
宽袖 + 银机关腰扣 + 灰垂带 + 高马尾发髻。

渲染：椭球/锥管/椭圆台拼三维网格 → 顶点法线 → 自写 z-buffer 光栅化 +
主光/补光/环境/边缘光/Blinn 高光 → 4x 超采样 LANCZOS 降采样。

★ 底色（albedo）直接取立绘像素
-------------------------------
只靠程序化配色永远对不上手绘的衣纹走向、交领弧度、发丝结构（前五版的死因）。
本版把立绘按「等头高 + 同脸轴」投影到渲染画面上当 albedo，再乘**低对比**光照调制
（`TEX_LO=0.78`、`TEX_HI=0.40`，用满对比会把画师的明暗再压一遍，显脏），
镜面高光减半（`sp*0.55`）。立绘淡出区没有像素 → 自动回退程序化材质色。
四向处理：down `hor=1.0`；left/right `hor=1.18` + 横向偏移 15px（脸落向行进方向，
压太多脸会变竖条，实测 1.42 比正面硬贴更难看）；up 镜像 `hor=1.30` 且
`TEX_SKIP_UP` 把整个头退回程序化色（否则正面脸会被投到后脑勺上）。

输出契约（不可改）
------------------
    godot/assets/char/player_shenqingya.png      768x960  4 列x4 行（单帧 192x240）
    godot/assets/char/player_shenqingya_run.png 1152x960  6 列x4 行（单帧 192x240）
    行序 down / left / right / up，帧底不烘焙阴影。

用法
----
    python tools/art/hd_char_hd2.py            # 出双表
    python tools/art/hd_char_hd2.py --preview  # 只出对照图，不动资产
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT_DIR = os.path.join(APP, "godot", "assets", "char")
PORTRAIT = os.path.join(APP, "godot", "assets", "portrait", "shenqingya.png")

FW, FH = 192, 240
COLS, ROWS = 4, 4
RUN_COLS = 6
DIRS = ("down", "left", "right", "up")

SS = 4
BODY_H = 0.94
ORTHO = FH * BODY_H

# ---- 光 ----
L_KEY = np.array([-0.34, 0.56, 0.76]); L_KEY /= np.linalg.norm(L_KEY)
L_FILL = np.array([0.74, -0.20, 0.40]); L_FILL /= np.linalg.norm(L_FILL)
AMB = 0.330
D_KEY = 1.06
D_FILL = 0.20
SPEC_K = 0.24
SPEC_P = 24.0
RIM_K = 0.24
USE_POR_TEX = True
# ★ 是否对贴图做去光照（delighting）。关掉就退回「立绘直接当底色」的旧行为
#   —— 那正是「纸片人」的成因，只留作对照。
USE_DELIGHT = True
TEX_DELIGHT_R = 11.0          # 求低频明暗的高斯半径（source px）
TEX_DELIGHT_POW = 0.72       # 除掉的明暗强度；1.0=全除（纯色块），0.78 留 22% 褶皱
TEX_MEAN = 0.76              # 归一后的平均反射率（对应「中等亮度材质」）
TEX_GAIN = 0.70              # 曝光：0.70 让白袍落在 0.70..0.85，梯度不被削平
# ★ Reinhard 色调映射：白袍正面会到 1.0 以上，硬 clip 会把整个正面削成同一片纯白
#   （原本的「一片死白」就是这么来的）。滚降后高光区仍有层次。
TONE_ON = True
TONE_WHITE = 1.38            # 滚降白点：越小高光滚得越早、画面越柔

# ---- 与场景统一视觉语言（见文件尾 _style_pass 的 docstring）----
# 实测 NPC 阿禾/老铁：平均饱和度 0.33/0.30、亮度 p95 201/198、
# 轮廓带 79~81% 是 lum<60 的暗像素、描边厚 3~5px @160。
# 主角第七版：饱和度 0.18、p95 141、**完全没有描边** —— 这就是「像贴上去的」。
STYLE_ON = True
STYLE_SAT = 1.22         # 饱和度倍率（0.18 → ≈0.33，对齐 NPC）
STYLE_CONTRAST = 1.22    # 对比度
STYLE_LIFT = 0.012       # 整体提亮（让白袍高光进 195~205）
OUTLINE_ON = True
OUTLINE_PX = 2           # 描边厚度（192×240 帧坐标 = 屏幕约 1.3px）
OUTLINE_COLOR = (0.085, 0.075, 0.115)
OUTLINE_MIX = 0.72       # 与本体色混合比例；1.0 = 纯色描边（会显脏）
# ★ 肤色提亮：实机里脸是全图最暗的一块（背光侧被 AMB×阴影×AO 压到 lum≈95，
#   而 NPC 的脸 lum≈190）。按「暖 + 有饱和」判据单独把皮肤往亮推，不动衣服。
SKIN_LIFT_ON = True
SKIN_LIFT = 0.26         # 往 1.0 推的比例（0=不提，1=全白）
SKIN_LIFT_MIN = 0.34     # 只处理「皮肤该有的亮度」以上，避免把暗红腰带当脸
# ★ 垂直环境梯度：靠下越暗。人眼用这条梯度判断"身体有高度、站在地上"。
AMB_GRAD_TOP = 1.02          # 头顶处的环境系数
AMB_GRAD_BOT = 0.74          # 脚底处的环境系数
TEX_SPEC = 0.85              # 贴图区的镜面强度系数（去光照后可以给足）
# ★ 屏幕空间环境光遮蔽：纸片感的根因是「所有地方一样亮」，缝隙从不压暗。
AO_ON = True
AO_STRENGTH = 0.56           # 遮蔽最强压暗比例（1.0 = 全黑）
AO_RADIUS_PX = 7.0           # 大半径（@1x 像素）；越小只压出很细的缝
AO_RADIUS2_PX = 2.2          # 小半径，压出贴边的小缝
AO_DEPTH_SCALE = 0.055       # 深度差多少算「完全挡住」（身高单位）
AO_BIAS = 0.0016             # 忽略亚像素级深度差，避免自遮蔽
AO_SAMPLES = 14              # 每圈方向数
# ★ 投影阴影。纸片感的另一半原因：部件之间没有互相挡光。
SHADOW_ON = True
SHADOW_RES = 640             # 光空间深度图分辨率
SHADOW_STRENGTH = 0.55       # 完全阴影时主光衰减比例
SHADOW_BIAS = 0.010          # 深度偏置（光空间单位），防自遮挡条纹
SHADOW_SOFT = 1              # PCF 半径（像素）：1 = 3x3       # ★ 用立绘当贴图（关掉=纯程序化配色，用于对比）
TEX_LO = 0.78            # 贴图光照调制下限
TEX_HI = 0.40
TEX_WRAP = True              # ★ 沿身体圆柱包裹贴图（关掉 = 旧的屏幕投影 = 纸片人）
TEX_WRAP_GAIN = 1.06
# 这些材质不做背面折返：头的背面必须是干净发色，否则侧视会出现"两张脸镜像"
TEX_NOFOLD = frozenset(("hair", "hair_d", "hair_l", "skin", "skin_d",
                        "eye_w", "iris", "pupil", "brow", "lip"))
# 五官永远不用贴图：贴图只给颜色，结构（眼球/眉）必须由几何决定。
# 否则立绘上的眼睛像素会被采样到球面眼球上，正脸变成一块平涂的米色圆盘。
# ★ 整个头部都不吃贴图：球面把「头这一行」的立绘取样到脸上时，脸两侧会各
#   采到 1/4 的头发（立绘里脸只占头宽 1/3），正脸必然糊成褐色斑块，而且五
#   官的几何会被这些像素盖掉。头部的发丝与五官全部交给几何 + 材质色。
TEX_SKIP_ALWAYS = frozenset(("hair", "hair_d", "hair_l", "skin", "skin_d",
                             "eye_w", "iris", "pupil", "brow", "lip"))         # 包裹半径增益
TEX_HOR_SIDE = 1.18      # 侧视横向压缩倍率（只轻微压，压多了脸变竖条）
TEX_HOR_UP = 1.30        # 背视横向压缩倍率
TEX_SHIFT_SIDE = 15.0    # 侧视横向偏移（源像素）：脸落向行进方向
TEX_SKIP_UP = frozenset(("hair", "hair_d", "hair_l", "skin", "skin_d",
                         "eye_w", "iris", "pupil", "brow", "lip"))            # 贴图光照调制幅度
RIM_COLOR = np.array([0.82, 0.92, 1.00])

# ---- 调色板（立绘实测：白/银灰 ~21%，深蓝 ~18%，黑 ~7%）----
PAL = {
    "robe":    (0.855, 0.870, 0.888),   # 白袍（立绘 #D8D8D8）
    "robe_d":  (0.560, 0.600, 0.660),
    "robe_l":  (0.952, 0.962, 0.972),
    "navy":    (0.145, 0.180, 0.278),   # 深蓝（立绘 #303048 / #181830）
    "navy_d":  (0.070, 0.090, 0.155),
    "navy_l":  (0.235, 0.292, 0.402),
    "blue":    (0.176, 0.430, 0.548),   # 亮蓝压边
    "blue_l":  (0.300, 0.592, 0.700),
    "silver":  (0.700, 0.712, 0.742),
    "silver_l":(0.872, 0.882, 0.902),
    "skin":    (0.972, 0.830, 0.690),   # 立绘 #E0C0A0 / #C0A080
    "skin_d":  (0.800, 0.610, 0.485),
    "hair":    (0.128, 0.110, 0.100),   # 立绘 median #372F28，主色 #202020
    "hair_d":  (0.062, 0.055, 0.052),
    "hair_l":  (0.360, 0.302, 0.252),
    "strap":   (0.396, 0.404, 0.436),
    "boot":    (0.235, 0.205, 0.170),
    "pants":   (0.185, 0.212, 0.290),
    "eye_w":   (0.878, 0.885, 0.892),
    "iris":    (0.212, 0.140, 0.100),
    "pupil":   (0.042, 0.038, 0.038),
    "brow":    (0.096, 0.082, 0.078),
    "lip":     (0.588, 0.360, 0.330),
}

MAT = {}
def _mat(name, color, spec=SPEC_K, shin=SPEC_P, rim=RIM_K, emis=0.0):
    MAT[name] = dict(c=np.asarray(color, dtype=np.float64), spec=spec, shin=shin,
                     rim=rim, emis=emis)

_mat("robe",    PAL["robe"],    spec=0.16, shin=18.0)
_mat("robe_d",  PAL["robe_d"],  spec=0.14, shin=18.0)
_mat("robe_l",  PAL["robe_l"],  spec=0.22, shin=22.0)
_mat("navy",    PAL["navy"],    spec=0.18, shin=20.0)
_mat("navy_d",  PAL["navy_d"],  spec=0.14, shin=18.0)
_mat("navy_l",  PAL["navy_l"],  spec=0.20, shin=22.0)
_mat("blue",    PAL["blue"],    spec=0.34, shin=38.0)
_mat("blue_l",  PAL["blue_l"],  spec=0.40, shin=46.0)
_mat("silver",  PAL["silver"],  spec=0.72, shin=80.0)
_mat("silver_l",PAL["silver_l"],spec=0.82, shin=94.0)
_mat("skin",    PAL["skin"],    spec=0.10, shin=18.0, emis=0.035)
_mat("skin_d",  PAL["skin_d"],  spec=0.07, shin=14.0, emis=0.020)
_mat("hair",    PAL["hair"],    spec=0.26, shin=30.0)
_mat("hair_d",  PAL["hair_d"],  spec=0.14, shin=20.0)
_mat("hair_l",  PAL["hair_l"],  spec=0.22, shin=26.0)
_mat("strap",   PAL["strap"],   spec=0.16, shin=20.0)
_mat("boot",    PAL["boot"],    spec=0.28, shin=32.0)
_mat("pants",   PAL["pants"],   spec=0.16, shin=20.0)
_mat("eye_w",   PAL["eye_w"],   spec=0.72, shin=100.0, rim=0.05)
_mat("iris",    PAL["iris"],    spec=0.80, shin=110.0, rim=0.03)
_mat("pupil",   PAL["pupil"],   spec=0.86, shin=130.0, rim=0.0)
_mat("brow",    PAL["brow"],    spec=0.20, shin=24.0)
_mat("lip",     PAL["lip"],     spec=0.26, shin=26.0)

# =====================================================================
# 身体比例（脚底 y=0，发顶 y=1.0；5.8 头身，照立绘折算）
# =====================================================================
Y_TOP       = 1.000
Y_SKULL     = 0.9580
Y_CHIN      = 0.6480
Y_HEAD_C    = 0.8030
R_HEAD_X    = 0.1500
R_HEAD_Y    = 0.1580
R_HEAD_Z    = 0.1420
Y_NECK      = 0.6300
Y_SHOULDER  = 0.6000
Y_CHEST     = 0.5600
Y_WAIST     = 0.5000
Y_HIP       = 0.3800
Y_HEM       = 0.1500          # 白袍外摆下缘（膝下）—— 再短就露出 30% 身高的裸腿 = 高跷
Y_SKIRT_BOT = 0.1200          # 深蓝内衬短里衬，只在白袍口内侧露一点
Y_KNEE      = 0.1500
Y_ANKLE     = 0.0450
HW_SHOULDER = 0.2000
HW_WAIST    = 0.1500
HW_HIP      = 0.1900
HW_HEM      = 0.2650
HW_SKIRT    = 0.2450
LEG_X       = 0.0620
ARM_R0      = 0.0720
ARM_R1      = 0.0360


# =====================================================================
# 网格原语
# =====================================================================
def _ellipsoid(rx, ry, rz, seg=24, ring=16, cy=0.0, squash_bottom=1.0, taper_bot=0.16):
    verts = []
    for i in range(ring + 1):
        v = i / ring
        phi = v * math.pi
        sy = math.cos(phi)
        sr = math.sin(phi)
        y = cy + ry * sy
        if sy < 0.0:
            y = cy + ry * sy * squash_bottom
        taper = 1.0 - taper_bot * max(0.0, -sy) ** 1.5
        for j in range(seg):
            th = (j / seg) * 2.0 * math.pi
            verts.append((rx * sr * math.cos(th) * taper, y,
                          rz * sr * math.sin(th) * taper))
    faces = []
    for i in range(ring):
        for j in range(seg):
            a = i * seg + j
            b = i * seg + (j + 1) % seg
            c = (i + 1) * seg + j
            d = (i + 1) * seg + (j + 1) % seg
            faces.append((a, c, b))
            faces.append((b, c, d))
    return np.array(verts, dtype=np.float64), np.array(faces, dtype=np.int32)


def _tube(pts, radii, seg=16, cap0=True, cap1=True, squash=1.0):
    pts = np.asarray(pts, dtype=np.float64)
    radii = np.asarray(radii, dtype=np.float64)
    if radii.ndim == 0:
        radii = np.full(len(pts), float(radii))
    n = len(pts)
    tans = np.zeros_like(pts)
    tans[0] = pts[1] - pts[0]
    tans[-1] = pts[-1] - pts[-2]
    for i in range(1, n - 1):
        tans[i] = pts[i + 1] - pts[i - 1]
    ln = np.linalg.norm(tans, axis=1)
    ln[ln < 1e-9] = 1.0
    tans = tans / ln[:, None]
    up = np.array([0.0, 1.0, 0.0])
    verts = []
    for i in range(n):
        t = tans[i]
        ref = up if abs(np.dot(t, up)) < 0.95 else np.array([1.0, 0.0, 0.0])
        u = np.cross(t, ref); u /= max(1e-9, np.linalg.norm(u))
        w = np.cross(t, u)
        for j in range(seg):
            th = (j / seg) * 2.0 * math.pi
            verts.append(pts[i] + u * (radii[i] * math.cos(th)) +
                         w * (radii[i] * math.sin(th) * squash))
    faces = []
    for i in range(n - 1):
        for j in range(seg):
            a = i * seg + j
            b = i * seg + (j + 1) % seg
            c = (i + 1) * seg + j
            d = (i + 1) * seg + (j + 1) % seg
            faces.append((a, b, c))
            faces.append((b, d, c))
    if cap0:
        ci = len(verts); verts.append(tuple(pts[0]))
        for j in range(seg):
            faces.append((ci, (j + 1) % seg, j))
    if cap1:
        ci = len(verts); verts.append(tuple(pts[-1]))
        base = (n - 1) * seg
        for j in range(seg):
            faces.append((ci, base + j, base + (j + 1) % seg))
    return np.array(verts, dtype=np.float64), np.array(faces, dtype=np.int32)


def _frustum(y0, y1, hw0, hw1, hd0, hd1, seg=26, cap_top=True, cap_bot=False, cx=0.0,
             bow=0.0):
    """椭圆台。bow>0 时下缘向前（+z）外扩，用于袍摆/裙摆的前倾弧度。"""
    verts = []
    for k, (y, hw, hd) in enumerate(((y0, hw0, hd0), (y1, hw1, hd1))):
        for j in range(seg):
            th = (j / seg) * 2.0 * math.pi
            z = hd * math.sin(th)
            if k == 1 and bow:
                z += bow * max(0.0, math.sin(th))
            verts.append((cx + hw * math.cos(th), y, z))
    faces = []
    for j in range(seg):
        a = j; b = (j + 1) % seg; c = seg + j; d = seg + (j + 1) % seg
        faces.append((a, b, c))
        faces.append((b, d, c))
    if cap_top:
        ci = len(verts); verts.append((cx, y0, 0.0))
        for j in range(seg):
            faces.append((ci, j, (j + 1) % seg))
    if cap_bot:
        ci = len(verts); verts.append((cx, y1, 0.0))
        for j in range(seg):
            faces.append((ci, seg + (j + 1) % seg, seg + j))
    return np.array(verts, dtype=np.float64), np.array(faces, dtype=np.int32)


def _ring(y, hw, hd, thick, height, seg=30, cx=0.0):
    verts = []
    for k in range(2):
        yy = y + height * (0.5 - k)
        g = 1.0 if k == 0 else 0.55
        for j in range(seg):
            th = (j / seg) * 2.0 * math.pi
            verts.append((cx + (hw + thick * g) * math.cos(th), yy,
                          (hd + thick * g) * math.sin(th)))
    faces = []
    for j in range(seg):
        a = j; b = (j + 1) % seg; c = seg + j; d = seg + (j + 1) % seg
        faces.append((a, b, c)); faces.append((b, d, c))
    return np.array(verts, dtype=np.float64), np.array(faces, dtype=np.int32)


def _arc_shell(y0, y1, hw0, hw1, hd0, hd1, th0, th1, steps=14, rscale=1.006):
    """贴着椭圆台表面的一段弧形薄壳（用于侧片 / 门襟 / 压边）。

    `_frustum` 是整圈；想在袍子上贴一条色带，用整圈再加偏移会**戳出轮廓外**
    （侧视下变成一块悬空平板）。这里只生成 [th0, th1] 这一段的表面，半径乘
    rscale 略微浮出，既贴身又不会穿模。

    角度约定同 `_frustum`：x = hw*cos(th)，z = hd*sin(th)，th=90° 是正前方。
    """
    verts = []
    for (y, hw, hd) in ((y0, hw0, hd0), (y1, hw1, hd1)):
        for i in range(steps + 1):
            th = math.radians(th0 + (th1 - th0) * i / steps)
            verts.append((hw * rscale * math.cos(th), y, hd * rscale * math.sin(th)))
    faces = []
    row = steps + 1
    for j in range(steps):
        a = j; b = j + 1; c = row + j; d = row + j + 1
        faces.append((a, b, c))
        faces.append((b, d, c))
    return np.array(verts, dtype=np.float64), np.array(faces, dtype=np.int32)


HW_CHEST_ = (HW_SHOULDER * 0.94 + HW_WAIST * 1.02) * 0.5


def _torso_at(y):
    """躯干在高度 y 处的椭圆半轴 (hw, hd)。

    必须是**同一个插值**，否则贴面件会浮出躯干表面（侧视变成一块悬空板）。
    """
    ytop = Y_SHOULDER + 0.006
    if y >= Y_CHEST:
        t = (ytop - y) / max(1e-6, (ytop - Y_CHEST))
        hw0, hw1 = HW_SHOULDER * 0.94, HW_CHEST_
        hd0, hd1 = HW_SHOULDER * 0.62, HW_CHEST_ * 0.84
    else:
        t = (Y_CHEST - y) / max(1e-6, (Y_CHEST - (Y_WAIST + 0.004)))
        hw0, hw1 = HW_CHEST_, HW_WAIST * 1.02
        hd0, hd1 = HW_CHEST_ * 0.84, HW_WAIST * 0.86
    t = min(1.0, max(0.0, t))
    return hw0 + (hw1 - hw0) * t, hd0 + (hd1 - hd0) * t


def _surface_z(x, y, scale=1.012):
    """躯干前表面上 (x, y) 处的 z。

    `x` 必须钳到躯干半宽以内：超出后 `1-k*k` 变负、z 被钳成 0，那块布就会
    **平铺在躯干外侧**（正是披肩伸出两块深蓝尖翼的原因）。
    """
    hw, hd = _torso_at(y)
    k = max(-0.94, min(0.94, x / max(1e-6, hw)))
    return hd * math.sqrt(max(0.0, 1.0 - k * k)) * scale


def _front_strip(top, bot, half_w, steps=10, scale=1.014):
    """贴着躯干前表面的一条斜带（用于交领 / 门襟 / 内衬 V）。

    top/bot 为 (x, y)。每行沿 x 方向取 half_w 的半宽，z 按该行躯干椭圆算，
    所以这条带子永远贴在胸口的弧面上，侧视也不会伸出去。
    """
    (x0, y0), (x1, y1) = top, bot
    verts = []
    for i in range(steps + 1):
        t = i / steps
        x = x0 + (x1 - x0) * t
        y = y0 + (y1 - y0) * t
        for sx in (-1.0, 1.0):
            xx = x + sx * half_w
            verts.append((xx, y, _surface_z(xx, y, scale)))
    faces = []
    for i in range(steps):
        a = i * 2
        faces.append((a, a + 1, a + 2))
        faces.append((a + 1, a + 3, a + 2))
    return np.array(verts, dtype=np.float64), np.array(faces, dtype=np.int32)


def _box(cx, cy, cz, hx, hy, hz):
    v = []
    for sy in (-1, 1):
        for sz in (-1, 1):
            for sx in (-1, 1):
                v.append((cx + sx * hx, cy + sy * hy, cz + sz * hz))
    faces = [
        (0, 1, 3), (0, 3, 2),
        (4, 6, 7), (4, 7, 5),
        (0, 4, 5), (0, 5, 1),
        (2, 3, 7), (2, 7, 6),
        (0, 2, 6), (0, 6, 4),
        (1, 5, 7), (1, 7, 3),
    ]
    return np.array(v, dtype=np.float64), np.array(faces, dtype=np.int32)


def _merge(chunks):
    V = []; F = []; mats = []; fmat = []
    off = 0
    for idx, (v, f, m) in enumerate(chunks):
        if len(v) == 0 or len(f) == 0:
            continue
        V.append(v); F.append(f + off); mats.append(m)
        fmat.append(np.full(len(f), idx, dtype=np.int32))
        off += len(v)
    if not V:
        return (np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int32), [],
                np.zeros(0, dtype=np.int32))
    return (np.concatenate(V, axis=0), np.concatenate(F, axis=0),
            mats, np.concatenate(fmat))


# =====================================================================
# 头发：闭合球面壳 + 脸窗径向压回（成人男性，中分高马尾）
# =====================================================================
def _soft(x, inner, band):
    t = min(1.0, max(0.0, (abs(x) - inner) / max(1e-6, band)))
    return 1.0 - t * t * (3.0 - 2.0 * t)


# 耳侧开窗开关：0.0 = 关（默认）。打开会让侧视多露出一大片头侧皮肤，
# 但那片区域既没有耳朵也没有五官，读作「头套挖洞」比闭着更差。
EAR_OPEN = 0.0


def _dir_band(aa, lo, hi, soft):
    """方位角带通：aa 在 [lo, hi] 内为 1，两侧各用 soft 度平滑到 0。"""
    if aa <= lo - soft or aa >= hi + soft:
        return 0.0
    if aa < lo:
        t = (aa - (lo - soft)) / soft
        return t * t * (3.0 - 2.0 * t)
    if aa > hi:
        t = (aa - hi) / soft
        return 1.0 - t * t * (3.0 - 2.0 * t)
    return 1.0


def _hair_rr(a_deg, th_deg):
    """头发壳半径倍率。a=0 正前方，th=0 头心，+90 颅顶，-90 颈底。

    脸窗用「径向压回」而非「剪洞」：剪洞会留下开放边界，屏幕上是两片黑旗
    + 阶梯状发际线；压回则整颗球面闭合，发际线是一条真正的曲线。

    ★ 窗口宽度必须**先保持满宽再收**：`u` 用 `(aa-STAY)/FADE` 而不是
    `aa/phi_shape`。早先 `u = aa/64` 让窗口在 64° 处就收成一条缝，投影到
    正面看就是「一张窄脸夹在两片黑发里」= 戴头套。
    """
    aa = abs(a_deg)
    # ★ 方位窗的宽度由下面 `w` 里的 `_soft(a_deg, STAY, FADE)` 直接决定：
    #   0~STAY 窗口满开（正交投影下脸宽 = sin(STAY) × 头宽），
    #   STAY~STAY+FADE 平滑收回到头发壳。phi_mask 只是这两个数之和，便于阅读。
    STAY, FADE = HAIR_STAY, HAIR_FADE
    # ★ 发际线随高度后退：眼睛以上头发盖到太阳穴（窄脸），眼睛以下沿鬓角
    #   往后收，露出脸颊与下颌。否则侧视（中心是 ±90°）必然全是头发 ——
    #   纯方位窗在几何上无法同时满足「正面窄脸」和「侧面看得见脸」。
    low = min(1.0, max(0.0, (-th_deg - 8.0) / 46.0))
    STAY = STAY + HAIR_STAY_LOW * low
    phi_mask = STAY + FADE
    u = min(1.0, max(0.0, (aa - STAY) / FADE))
    # 发际线：正中略高（露额头），到 STAY 之前几乎不变，之后才降到太阳穴
    th_top = 30.0 - 20.0 * (u ** 1.2) - 5.0 * math.exp(-(a_deg / 6.0) ** 2)
    # 下颌：正中到下巴，两侧收到耳前再往上（拉长两颊 = 窄长脸）
    th_bot = -68.0 + 40.0 * (u ** 1.7)
    mid = (th_top + th_bot) * 0.5
    half = (th_top - th_bot) * 0.5
    # ★ 方位窗必须用 STAY/FADE 作基准。写成 `_soft(a_deg, phi_mask - 10, 9)`
    #   会让窗口在 0~74° 全部满开（sin74° = 0.96），脸占满整个头宽 = 圆脸。
    w = _soft(a_deg, STAY, FADE) * _soft(th_deg - mid, half - 7.0, 8.0)
    # ★ 耳前开口：侧视时屏幕中心是 a=±90°，脸颊/下颌的侧面全落在
    #   a∈[60,122] 这一带（正面只投影到屏幕最外侧 13%，不影响脸宽）。
    #   高度门让颅顶与额头保持满头头发，只在下半头把这段压回头内。
    # ★ 阈值必须对齐「额线」而不是「头心」：眼睛在 th ≈ -4°，
    #   脸颊/下颌在 -20° ~ -45°。写成 (-th-2)/38 时眼睛那一行
    #   ear_gate 只有 0.045 —— 侧视等于没开窗。
    ear_gate = min(1.0, max(0.0, (10.0 - th_deg) / 26.0)) * EAR_OPEN
    if ear_gate > 0.0:
        w = max(w, _dir_band(aa, 60.0, 122.0, 18.0) * ear_gate)
    return 1.030 - 0.092 * w


# 头发壳前向截平的值：0.40·R_HEAD_Z ≈ 颧骨位置。调大 = 头发更包脸（侧视更少脸），
# 调小 = 头发更贴脸侧（正视发帘变窄）。
# ★ 已退场：近侧压缩（_hair_shell 的 near 分支）取代了它。保留常量仅供对照。
ZMAX = R_HEAD_Z * 1.10
# ---- 袍摆纵向褶皱 ----
# 光滑椭台在近似圆柱段法线恒定 -> 光照恒定 -> 读作一块平涂。
# 半径按方位角做 6 周期扰动，法线随方位角变化就能读出竖褶。
SKIRT_PLEAT = 0.060     # 褶皱深度（半径的相对扰动幅度）
SKIRT_PLEAT_N = 6       # 褶数（一周）
# 贴图覆盖不到的地方（立绘是半身像，袍摆下半截没有贴图）用程序化褶皱明暗兜底：
# 相位与上面的几何褶皱对齐，读作同一件衣服的折痕。
PLEAT_SHADE = 0.13
# ---- 脸窗（_hair_rr）：正面脸宽 ∝ sin(STAY + STAY_LOW·low) ----
#   实测判据见 _headmeas2.py（材质差分，与光照无关）。
HAIR_STAY = 34.0        # 眼睛以上那一带的窗口半宽（度）
HAIR_STAY_LOW = 6.0     # 下颌处额外放开的度数
HAIR_FADE = 24.0        # 窗口边缘平滑收回到头发壳的宽度（度）
# 扫描依据（_scan_face.py，31 组）：left/right 恒为 0.452/0.476，与这三项无关
# —— 侧视露脸完全由 _hair_shell 的近侧压缩决定；正面 0.737→0.579。
# ---- 侧视近侧头发压缩（见 _hair_shell 注释；四个参数供 _scan_near.py 扫描定参）----
HAIR_NEAR_AMT = 0.72      # 最大压缩量（1-AMT = 残余倍率）
HAIR_NEAR_Z0 = 0.05       # front 起点，单位 R_HEAD_Z（越大越靠后）
HAIR_NEAR_ZSPAN = 0.95    # front 从 0 到 1 跨越的 z 宽度
HAIR_CROWN_TH = 8.0       # 超过该 th（度）才逐步恢复头发，保颅顶
HAIR_CROWN_SPAN = 16.0


def _hair_shell(direction="down"):
    seg, rows = 144, 74
    # ★ 侧视专用：近侧（朝相机那一半）头发必须收进头球内部，见文件头说明。
    #   left 视角深度是 +x，right 视角深度是 -x（与 _rotate_y 一致）。
    near = 0.0 if direction in ("down", "up") else (1.0 if direction == "left" else -1.0)
    verts = []
    for i in range(rows + 1):
        th = -90.0 + 180.0 * i / rows
        st, ct = math.sin(math.radians(th)), math.cos(math.radians(th))
        for j in range(seg):
            a = -180.0 + 360.0 * j / seg
            rr = _hair_rr(a, th)
            sa, ca = math.sin(math.radians(a)), math.cos(math.radians(a))
            # ★ 侧面的发帘在 z 方向后退：侧视屏幕横坐标就是 -z，所以这一步
            #   直接决定「侧视能看见多少脸」。正面投影用 sin(a)，与 z 无关，
            #   因此脸宽不受影响。
            # 高度门必须在眼睛高度就已生效：th=0 时 0.76，th=-10 时 1.0。
            # ★ 头发壳的前向截平（front-cap）：真人侧面的头发是贴在脸侧的一片，
            #   前缘落在颧骨之后，而不是把鼻子/眼睛整个包进一个球里。
            #   - 正视用 sin(a)·Rx 决定屏幕横坐标，与本行无关 → 脸宽不变；
            #   - 侧视屏幕横坐标是 -z，夹到 -ZMAX 后头发只占屏幕中段，
            #     z > ZMAX 那整块脸（眉/眼/鼻/前颊）就整片露出来。
            #   ⚠ 只在**侧面那一带**截平（band=0 处完全不动），否则正前方
            #     的头发也被夹到颧骨位置 → 额头裸露变秃头。
            xx = sa * ct * R_HEAD_X * rr
            zz = ca * ct * R_HEAD_Z * rr
            if near != 0.0 and xx * near > 0.0:
                # ★ 只压「最前面 40% 的 z 段」。整段都压会露出整片头皮
                #   （额头/颅侧/耳后全是肤色 = 剃光头）；真实侧脸是
                #   「前缘一条 profile + 后面一整块头发」。
                #   front: z >= 1.00Rz → 1；z <= 0.30Rz → 0。
                front = min(1.0, max(0.0, (zz / R_HEAD_Z - HAIR_NEAR_Z0) / HAIR_NEAR_ZSPAN))
                # ★ 颅顶不压：th > HAIR_CROWN_TH 处必须保留头发盖住头顶。
                crown = min(1.0, max(0.0, (HAIR_CROWN_TH - th) / HAIR_CROWN_SPAN))
                crown = min(1.0, crown)
                xx *= 1.0 - HAIR_NEAR_AMT * front * crown
            verts.append((xx, Y_HEAD_C + st * R_HEAD_Y * rr, zz))
    faces = []
    for i in range(rows):
        for j in range(seg):
            a = i * seg + j
            b = i * seg + (j + 1) % seg
            c = a + seg
            d = b + seg
            faces.append((a, c, b))
            faces.append((b, c, d))
    return np.array(verts, dtype=np.float64), np.array(faces, dtype=np.int32)


def _shell_pt(a_deg, th_deg, extra=1.0):
    """头发壳表面上的点（a=0 正前方，th=+90 颅顶）。extra 用于略微浮出表面。"""
    rr = _hair_rr(a_deg, th_deg) * extra
    st, ct = math.sin(math.radians(th_deg)), math.cos(math.radians(th_deg))
    sa, ca = math.sin(math.radians(a_deg)), math.cos(math.radians(a_deg))
    return (sa * ct * R_HEAD_X * rr,
            Y_HEAD_C + st * R_HEAD_Y * rr,
            ca * ct * R_HEAD_Z * rr)


def _bangs():
    """中分刘海：两撇厚发从发际线正中斜下盖住额头两侧。

    没有它，`_hair_rr` 那段光滑的发际线在 8× 下就是「一顶黑泳帽」——
    头发的**结构**必须由可见的发束给出，不能只有轮廓。
    每撇用 3 条并排的细管（厚度不一）贴壳表面，中分处留 3° 的缝。
    """
    out = []
    for s in (-1.0, 1.0):
        for k, (a0, a1, th_top, th_bot, r) in enumerate((
                (6.0, 44.0, 34.0, 4.0, 0.0125),
                (16.0, 56.0, 30.0, -2.0, 0.0135),
                (30.0, 66.0, 24.0, -10.0, 0.0115))):
            pts = []
            n = 7
            for i in range(n):
                t = i / (n - 1.0)
                aa = s * (a0 + (a1 - a0) * t)
                th = th_top + (th_bot - th_top) * (t ** 0.82)
                pts.append(_shell_pt(aa, th, 1.012 + 0.010 * (1.0 - t)))
            v, f = _tube(pts, [r * 1.15, r, r * 0.92, r * 0.84, r * 0.72, r * 0.56,
                               r * 0.34], seg=8, cap0=True, cap1=True, squash=0.60)
            out.append((v, f, "hair"))
    return out


def _front_locks(swing=0.0):
    """耳前两束长鬓发：从太阳穴垂到胸口（立绘最显眼的发型特征）。

    分 4 段，每段半径递减，末梢收尖；带一点向外的弧度避免贴脸。
    """
    out = []
    sw = 0.008 * swing
    for s in (-1.0, 1.0):
        # 半径必须小（0.0175 ≈ 头宽的 23%，等于在脸两边各挂一条粗黑带）
        # ★ z 从 0.34R 收到 0.20R：起点仍在耳前，但不压住脸颊中央。
        # ★ 半径从 0.0076 加到 0.0112（约头半宽 15%）：0.0076 只有 10%，
        #   160px 下是两根细黑线，读作铁丝而不是头发。加粗的部分朝**外侧**
        #   长（x 系数同步 +5%），不往脸中线挤。
        # ★ 侧发只垂到下颌，且不外张：早先末点在 `Y_SHOULDER+0.002`、
        #   最宽处 `R_HEAD_X*1.10`（比头还宽），160px 下两条宽黑带与头发壳
        #   连成一片，读作「兜帽的两侧」。立绘的鬓发到胸口但**窄**。
        pts = [(s * R_HEAD_X * 0.97, Y_HEAD_C + R_HEAD_Y * 0.34, R_HEAD_Z * 0.20),
               (s * R_HEAD_X * 1.02, Y_HEAD_C - R_HEAD_Y * 0.24, R_HEAD_Z * 0.24 + sw),
               (s * R_HEAD_X * 1.00, Y_HEAD_C - R_HEAD_Y * 0.62, R_HEAD_Z * 0.22 + sw),
               (s * R_HEAD_X * 0.95, Y_CHIN - 0.030, R_HEAD_Z * 0.17 + sw * 1.4),
               (s * R_HEAD_X * 0.90, Y_CHIN - 0.010, R_HEAD_Z * 0.12 + sw * 1.8)]
        v, f = _tube(pts, [0.0086, 0.0080, 0.0070, 0.0050, 0.0018],
                     seg=9, cap0=True, cap1=True, squash=0.72)
        out.append((v, f, "hair"))
    return out


def _sideburns():
    """鬓角：贴着耳前的一小片短发，垂到下颌角为止（不做垂到胸前的长发）。"""
    out = []
    for s in (-1.0, 1.0):
        # ★ 必须落在耳后（z 取负）。放在 z>0 时方位角只有 74°，
        #   正好是侧视时屏幕中央那片脸颊，一根 0.013 的管子就能把脸糊没。
        pts = [(s * R_HEAD_X * 0.90, Y_HEAD_C + R_HEAD_Y * 0.26, -R_HEAD_Z * 0.12),
               (s * R_HEAD_X * 0.97, Y_HEAD_C - R_HEAD_Y * 0.18, -R_HEAD_Z * 0.10),
               (s * R_HEAD_X * 0.90, Y_HEAD_C - R_HEAD_Y * 0.60, -R_HEAD_Z * 0.08),
               (s * R_HEAD_X * 0.80, Y_HEAD_C - R_HEAD_Y * 0.88, -R_HEAD_Z * 0.04)]
        v, f = _tube(pts, [0.0082, 0.0072, 0.0052, 0.0020], seg=10,
                     cap0=True, cap1=True, squash=0.75)
        out.append((v, f, "hair"))
    return out


def _nape_hair():
    """后颈的一层短发（背视时后脑不能露皮肤）。"""
    v, f = _frustum(Y_HEAD_C - R_HEAD_Y * 0.30, Y_NECK - 0.008,
                    R_HEAD_X * 0.86, R_HEAD_X * 0.56,
                    R_HEAD_Z * 0.20, R_HEAD_Z * 0.10, seg=18, cap_top=False)
    vv = v.copy(); vv[:, 2] -= R_HEAD_Z * 0.52
    return [(vv, f, "hair")]


def _bun():
    """头顶偏后的小发髻 + 银箍（立绘：小丸子，下面一圈银白发带）。"""
    out = []
    bc_y = Y_SKULL + R_HEAD_Y * 0.16
    bc_z = -R_HEAD_Z * 0.30
    v, f = _ellipsoid(R_HEAD_X * 0.36, R_HEAD_Y * 0.24, R_HEAD_Z * 0.34,
                      seg=16, ring=12)
    vv = v.copy(); vv[:, 1] += bc_y; vv[:, 2] += bc_z
    out.append((vv, f, "hair"))
    # 银箍：发髻根部一圈
    v, f = _ring(bc_y - R_HEAD_Y * 0.20, R_HEAD_X * 0.36, R_HEAD_Z * 0.34,
                 0.007, 0.016, seg=18)
    vv = v.copy(); vv[:, 2] += bc_z
    out.append((vv, f, "silver_l"))
    return out


def _ponytail(swing=0.0):
    """高马尾：从发髻后侧甩出，沿后脑垂到肩胛骨，带侧摆。"""
    s = swing
    bc_y = Y_SKULL + R_HEAD_Y * 0.10
    bc_z = -R_HEAD_Z * 0.42
    pts = [(0.0 + 0.008 * s, bc_y, bc_z),
           (R_HEAD_X * 0.16 + 0.020 * s, bc_y - R_HEAD_Y * 0.55, bc_z - R_HEAD_Z * 0.42),
           (R_HEAD_X * 0.24 + 0.040 * s, Y_HEAD_C - R_HEAD_Y * 0.85, bc_z - R_HEAD_Z * 0.58),
           (R_HEAD_X * 0.22 + 0.055 * s, Y_NECK - 0.048, bc_z - R_HEAD_Z * 0.52),
           (R_HEAD_X * 0.16 + 0.062 * s, Y_SHOULDER - 0.075, bc_z - R_HEAD_Z * 0.40)]
    v, f = _tube(pts, [0.0180, 0.0225, 0.0215, 0.0165, 0.0050], seg=14,
                 cap0=True, cap1=True, squash=0.82)
    return v, f


# =====================================================================
# 五官
# =====================================================================
def _head_z(x, y, push=0.0):
    dx = x / R_HEAD_X
    dy = (y - Y_HEAD_C) / R_HEAD_Y
    k = 1.0 - dx * dx - dy * dy
    k = max(0.05, k)
    return R_HEAD_Z * math.sqrt(k) + push


def _face_parts(direction):
    out = []
    down = direction == "down"
    side = direction in ("left", "right")
    if direction == "up":
        return out
    # 近侧方向：left 时相机看到 +x 面，right 时看到 -x 面（见 _rotate_y）。
    # 从前写反了，单眼一直画在远端，侧视因此只剩头发和鼻尖。
    sgn = 1.0 if direction == "left" else -1.0
    sxs = (-1.0, 1.0) if down else (sgn,)
    eye_y = Y_HEAD_C - R_HEAD_Y * 0.06
    for s in sxs:
        ex = s * R_HEAD_X * 0.36
        ez = _head_z(ex, eye_y, 0.0010)
        # 眼白（横长杏仁形）
        # ★ 尺寸按「160px 下还看得见」定：眼球宽度须 ≥ 头宽的 20%
        v, f = _ellipsoid(0.0198, 0.0120, 0.0080, seg=14, ring=10)
        vv = v + np.array([ex, eye_y, ez])
        out.append((vv, f, "eye_w"))
        # 虹膜
        v, f = _ellipsoid(0.0118, 0.0112, 0.0066, seg=12, ring=10)
        vv = v + np.array([ex - s * 0.0006, eye_y, ez + 0.0030])
        out.append((vv, f, "iris"))
        # 瞳孔
        v, f = _ellipsoid(0.0058, 0.0060, 0.0040, seg=10, ring=8)
        vv = v + np.array([ex - s * 0.0006, eye_y, ez + 0.0048])
        out.append((vv, f, "pupil"))
        # 上眼睑（压暗线，压住眼球上缘 → 不"瞪眼"）
        # ★ 上眼睑改用 brow（near-black）：hair_d 在暖肤色上对比不足，
        #   160px 下完全读不出，眼睛会变成一个空洞的白点。
        v, f = _ellipsoid(0.0208, 0.0050, 0.0084, seg=14, ring=8)
        vv = v.copy()
        vv[:, 0] += ex
        vv[:, 1] += eye_y + 0.0098
        vv[:, 2] += ez + 0.0008
        out.append((vv, f, "brow"))
        # 剑眉：外侧挑高、细长
        v, f = _ellipsoid(0.0210, 0.0032, 0.0060, seg=12, ring=8)
        vv = v.copy()
        vv[:, 0] += ex
        vv[:, 1] += eye_y + 0.0246
        # 剑眉：**外端挑高**。写成 -1.0 会让外端更低，正面读作「苦相/委屈」。
        vv[:, 1] += (vv[:, 0] - ex) * (0.46 * s)
        vv[:, 2] += _head_z(ex, eye_y + 0.019, 0.0003)
        out.append((vv, f, "brow"))
        if side:
            # 鼻梁/鼻尖：必须长在脸**正前方**（+z）。放在头的侧方
            # （±0.90·R_HEAD_X）时，从侧面看是一块贴在太阳穴上的肉色疙瘩。
            ny = Y_HEAD_C - R_HEAD_Y * 0.16
            nz = _head_z(0.0, ny, 0.0) + R_HEAD_Z * 0.055
            v, f = _ellipsoid(0.0072, 0.0130, 0.0075, seg=12, ring=10)
            vv = v + np.array([0.0, ny, nz])
            vv[:, 2] += np.clip(vv[:, 1] - ny, -0.02, 0.02) * 0.30
            out.append((vv, f, "skin_d"))
    # 鼻：只在正面画一小块鼻头；侧视用上面那块鼻凸
    if down:
        ny = Y_HEAD_C - R_HEAD_Y * 0.30
        v, f = _ellipsoid(0.0068, 0.0085, 0.0080, seg=12, ring=10)
        vv = v + np.array([0.0, ny, _head_z(0.0, ny, 0.0012)])
        out.append((vv, f, "skin_d"))
    # 嘴：薄唇一条
    mx = 0.0 if down else sgn * R_HEAD_X * 0.24
    my = Y_CHIN + R_HEAD_Y * 0.34
    v, f = _ellipsoid(0.0132, 0.0034, 0.0052, seg=12, ring=8)
    vv = v + np.array([mx, my, _head_z(mx, my, 0.0008)])
    out.append((vv, f, "lip"))
    return out


# =====================================================================
# 下身：腿 + 靴 + 深蓝内衬长裙 + 白袍外摆
# =====================================================================
def _legs(pl, pr, ll, lr):
    out = []
    for s, sw, lift in ((-1.0, pl, ll), (1.0, pr, lr)):
        hip = (s * LEG_X, Y_HIP, 0.0)
        knee = (s * LEG_X * 0.95, Y_KNEE, math.sin(sw * 0.62) * 0.030 - lift * 0.006)
        ank = (s * LEG_X * 0.90, Y_ANKLE + lift * 0.042,
               math.sin(sw) * 0.048 - lift * 0.016)
        v, f = _tube([hip, knee, ank], [0.0600, 0.0480, 0.0360], seg=14)
        out.append((v, f, "pants"))
        toe = (ank[0], Y_ANKLE * 0.32, ank[2] + 0.058)
        v, f = _tube([(ank[0], ank[1] + 0.036, ank[2]),
                      (ank[0], ank[1] - 0.006, ank[2] + 0.010),
                      (toe[0], toe[1], toe[2])],
                     [0.0400, 0.0420, 0.0270], seg=14)
        out.append((v, f, "boot"))
    return out


def _inner_skirt(swing=0.0):
    """深蓝内衬：腰 → 小腿。被白袍外摆整个罩住，只在袍摆下缘与正面开衩露出。"""
    out = []
    sway = 0.010 * swing
    v, f = _frustum(Y_HIP + 0.006, Y_SKIRT_BOT, HW_HIP * 0.82, HW_SKIRT * 0.96,
                    HW_HIP * 0.78, HW_SKIRT * 0.92, seg=26, cap_top=False)
    vv = v.copy()
    t = (Y_HIP - vv[:, 1]) / max(1e-6, (Y_HIP - Y_SKIRT_BOT))
    vv[:, 0] += sway * t
    out.append((vv, f, "navy"))
    # 里衬下缘亮蓝压边
    v, f = _frustum(Y_SKIRT_BOT + 0.011, Y_SKIRT_BOT, HW_SKIRT * 0.95, HW_SKIRT * 0.965,
                    HW_SKIRT * 0.91, HW_SKIRT * 0.925, seg=26, cap_top=False)
    vv = v.copy(); vv[:, 0] += sway
    out.append((vv, f, "navy_l"))
    return out


def _robe_skirt(swing=0.0):
    """白袍外摆：腰 → 小腿（立绘下半身就是一件长白袍）。

    深蓝侧片 / 亮蓝下缘都是**贴面弧壳**，不能用整圈 `_frustum` 加 x 偏移 ——
    那样会戳出轮廓外，侧视是一块悬空平板。
    """
    out = []
    sway = 0.014 * swing
    # 腰 → 髋（收）
    v, f = _frustum(Y_WAIST + 0.002, Y_HIP, HW_WAIST * 1.04, HW_HIP * 1.02,
                    HW_WAIST * 0.86, HW_HIP * 0.92, seg=30, cap_top=False)
    out.append((v, f, "robe"))
    # 髋 → 袍摆（缓张，下缘向前外扩 = 布料下垂）
    v, f = _frustum(Y_HIP, Y_HEM + 0.024, HW_HIP * 1.02, HW_HEM * 0.99,
                    HW_HIP * 0.92, HW_HEM * 0.95, seg=48, cap_top=False, bow=0.012)
    vv = v.copy()
    t = (Y_HIP - vv[:, 1]) / max(1e-6, (Y_HIP - Y_HEM))
    vv[:, 0] += sway * t
    # ★ 纵向褶皱（见 SKIRT_PLEAT 注释）。只缩放 x/z，不动 y。
    _th = np.arctan2(vv[:, 2], vv[:, 0])
    _k = 1.0 + SKIRT_PLEAT * np.sin(SKIRT_PLEAT_N * _th) * np.clip(t * 1.6, 0.0, 1.0)
    vv[:, 0] *= _k
    vv[:, 2] *= _k
    out.append((vv, f, "robe"))
    # 袍摆下缘亮蓝压边
    v, f = _frustum(Y_HEM + 0.024, Y_HEM, HW_HEM * 0.99, HW_HEM,
                    HW_HEM * 0.95, HW_HEM * 0.98, seg=48, cap_top=False, bow=0.012)
    vv = v.copy(); vv[:, 0] += sway
    _th = np.arctan2(vv[:, 2], vv[:, 0])
    _k = 1.0 + SKIRT_PLEAT * np.sin(SKIRT_PLEAT_N * _th)
    vv[:, 0] *= _k
    vv[:, 2] *= _k
    out.append((vv, f, "blue"))
    # 两侧深蓝侧片（立绘腰侧那道深蓝），贯穿整条袍摆
    for c in (180.0, 0.0):
        v, f = _arc_shell(Y_WAIST + 0.004, Y_HEM + 0.008,
                          HW_WAIST * 1.04, HW_HEM * 0.99,
                          HW_WAIST * 0.86, HW_HEM * 0.95,
                          c - 17.0, c + 17.0, steps=10, rscale=1.004)
        out.append((v, f, "navy"))
    # 正面开衩：从腰到袍摆的一道窄白里衬（走动时读出腿在动）
    v, f = _arc_shell(Y_WAIST + 0.002, Y_HEM + 0.006,
                      HW_WAIST * 1.04, HW_HEM * 0.99,
                      HW_WAIST * 0.86, HW_HEM * 0.95,
                      84.0, 96.0, steps=6, rscale=0.978)
    out.append((v, f, "robe_d"))
    return out


# =====================================================================
# 上身：白袍 + 交领 + 围巾披肩 + 腰带银扣 + 宽袖
# =====================================================================
def _torso():
    out = []
    v, f = _frustum(Y_SHOULDER + 0.006, Y_CHEST, HW_SHOULDER * 0.94, HW_CHEST_,
                    HW_SHOULDER * 0.62, HW_CHEST_ * 0.84, seg=30)
    out.append((v, f, "robe"))
    v, f = _frustum(Y_CHEST, Y_WAIST + 0.004, HW_CHEST_, HW_WAIST * 1.02,
                    HW_CHEST_ * 0.84, HW_WAIST * 0.86, seg=30, cap_top=False)
    out.append((v, f, "robe"))
    # 交领两条亮蓝斜缘：白胸板两侧的白—蓝分界线（细而利落）
    for s in (-1.0, 1.0):
        v, f = _front_strip((s * HW_SHOULDER * 0.345, Y_SHOULDER + 0.012),
                            (s * HW_SHOULDER * 0.075, Y_CHEST - 0.034),
                            HW_SHOULDER * 0.030, steps=10, scale=1.036)
        out.append((v, f, "blue"))
    # 立绘的深蓝围巾是**一条厚布绕颈一圈**（有体积的环），不是钉在肩上的平板。
    # 用闭合环形管做：环半径贴着脖子，管半径给足厚度。
    ring = []
    N = 26
    for i in range(N):
        t = i / float(N)
        ang = 2.0 * math.pi * t
        hw = HW_SHOULDER * 0.50
        hd = HW_SHOULDER * 0.38
        ring.append((math.cos(ang) * hw,
                     Y_SHOULDER + 0.004 - 0.016 * math.cos(ang) ** 2,
                     math.sin(ang) * hd))
    ring.append(ring[0])
    v, f = _tube(ring, [0.0205] * (N + 1), seg=12, cap0=False, cap1=False, squash=0.90)
    out.append((v, f, "navy"))
    # 领圈下沿一道亮蓝滚边（跟着环走，略细）
    ring2 = [(x * 1.02, y - 0.022, z * 1.02) for (x, y, z) in ring]
    v, f = _tube(ring2, [0.0072] * (N + 1), seg=10, cap0=False, cap1=False, squash=0.90)
    out.append((v, f, "navy_l"))
    # 背后垂布：从后颈垂到肩胛（立绘背后那块深蓝）
    v, f = _tube([(0.0, Y_SHOULDER + 0.020, -HW_SHOULDER * 0.40),
                  (0.0, Y_CHEST - 0.010, -HW_SHOULDER * 0.52),
                  (0.0, Y_CHEST - 0.090, -HW_SHOULDER * 0.48),
                  (0.0, Y_WAIST + 0.070, -HW_SHOULDER * 0.40)],
                 [0.052, 0.046, 0.036, 0.020], seg=12, cap0=False, squash=0.30)
    out.append((v, f, "navy"))
    # （围巾垂尾已删除：它们从颈圈前侧垂下时会变成两块悬在白衣上的深蓝碎片，
    #   深蓝色块交给肩轭就够了。）
    # ★ 深蓝披肩 = **开口的肩轭**：罩双肩 + 背后 + 两侧，正中前方留口。
    # 用整圈 `_frustum` 会把前胸整个盖成一块深蓝板（像马甲），必须开口。
    # 角度约定：th=90° 正前，0° 右，180° 左，-90°/270° 正后。
    # ★ 肩轭必须是**锥面**（下宽上窄），不能是上下等宽的竖直壳：
    #   上下半轴相等时侧视轮廓是个矩形，就是肩上那两块「翅膀」。
    #   真实披肩从颈根（≈0.45·HW）向下张开覆到三角肌外缘（≈1.0·HW）。
    for th0, th1 in ((-104.0, 52.0), (128.0, 284.0)):
        v, f = _arc_shell(Y_CHEST - 0.040, Y_SHOULDER + 0.040,
                          HW_SHOULDER * 1.000, HW_SHOULDER * 0.455,
                          HW_SHOULDER * 0.700, HW_SHOULDER * 0.520,
                          th0, th1, steps=20, rscale=1.004)
        out.append((v, f, "navy"))
    # 肩轭下摆一道亮蓝滚边（只在前半圈两侧露出）
    for th0, th1 in ((-104.0, 52.0), (128.0, 284.0)):
        v, f = _arc_shell(Y_CHEST - 0.040, Y_CHEST - 0.064,
                          HW_SHOULDER * 1.002, HW_SHOULDER * 0.996,
                          HW_SHOULDER * 0.701, HW_SHOULDER * 0.697,
                          th0, th1, steps=20, rscale=1.008)
        out.append((v, f, "navy_l"))
    # ★ 白胸板：贴在躯干**前面**的白色中央面板（开口处露出的就是它）
    v, f = _front_strip((0.0, Y_SHOULDER + 0.020),
                        (0.0, Y_CHEST - 0.034), HW_SHOULDER * 0.56,
                        steps=8, scale=1.012)
    out.append((v, f, "robe"))
    # 银色弧形护肩（立绘两肩各一块，扁而有厚度）
    for s in (-1.0, 1.0):
        v, f = _ellipsoid(HW_SHOULDER * 0.30, 0.0115, HW_SHOULDER * 0.25,
                          seg=14, ring=10, squash_bottom=0.55)
        vv = v.copy()
        vv[:, 0] += s * HW_SHOULDER * 0.74
        vv[:, 1] += Y_SHOULDER - 0.008
        out.append((vv, f, "silver"))
    return out


def _belt():
    """深蓝腰封 + 银色机关方扣（带铆钉）+ 两条下垂灰带。"""
    out = []
    v, f = _ring(Y_WAIST + 0.024, HW_WAIST * 1.04, HW_WAIST * 0.86, 0.006, 0.064, seg=30)
    out.append((v, f, "navy"))
    v, f = _ring(Y_WAIST + 0.062, HW_WAIST * 1.01, HW_WAIST * 0.83, 0.004, 0.011, seg=30)
    out.append((v, f, "blue"))
    cz = HW_WAIST * 0.86
    v, f = _box(0.0, Y_WAIST + 0.014, cz, HW_WAIST * 0.42, 0.0175, 0.0085)
    out.append((v, f, "silver"))
    v, f = _box(0.0, Y_WAIST + 0.014, cz + 0.0070, HW_WAIST * 0.26, 0.0105, 0.0050)
    out.append((v, f, "navy_d"))
    for s in (-1.0, 1.0):
        for k in (0.26, 0.56):
            v, f = _ellipsoid(0.0036, 0.0036, 0.0030, seg=8, ring=6)
            vv = v + np.array([s * HW_WAIST * k, Y_WAIST + 0.014, cz + 0.0092])
            out.append((vv, f, "silver_l"))
    for s in (-1.0, 1.0):
        v, f = _tube([(s * 0.0125, Y_WAIST - 0.014, cz * 0.94),
                      (s * 0.0160, Y_WAIST - 0.080, cz * 0.90),
                      (s * 0.0142, Y_HEM + 0.070, cz * 0.82)],
                     [0.0105, 0.0105, 0.0082], seg=10, squash=0.30)
        out.append((v, f, "strap"))
    return out


def _arm(s, swing):
    """手臂：白袍宽袖（上臂，宽而下垂）+ 深蓝护臂（小臂）+ 亮蓝袖口 + 手。

    立绘实测：上臂是**白袍宽袖**（#DBDBDB），小臂外侧才是深蓝护臂。
    宽袖末端外张（34° 斜切），是武侠白袍最典型的剪影，也是立绘里最宽的一处。
    """
    out = []
    # 整条手臂在**肩点以下**：肩 → 肘（略外撇）→ 腕（收回腰侧）→ 手。
    # 肘外撇是必要的：直上直下的手臂在 160px 下会和白袍糊成一根柱子。
    sh = np.array([s * HW_SHOULDER * 0.80, Y_SHOULDER - 0.014, 0.0])
    L1, L2 = 0.108, 0.104
    elb = sh + np.array([s * 0.050, -L1 * math.cos(swing * 0.55),
                         L1 * math.sin(swing * 0.55) * 0.9])
    wri = elb + np.array([-s * 0.034, -L2 * math.cos(swing),
                          L2 * math.sin(swing)])
    # 宽袖：肩 → 肘，半径**渐变**张开（不是中段鼓成球）
    mid = (sh + elb) * 0.5 + np.array([s * 0.014, -0.006, 0.0])
    cuff = elb + np.array([s * 0.006, -0.026, 0.0])
    v, f = _tube([sh, mid, cuff],
                 [ARM_R0 * 0.86, ARM_R0 * 1.14, ARM_R0 * 1.26],
                 seg=16, cap1=True, squash=0.90)
    out.append((v, f, "robe"))
    # ★ 袖口亮蓝压边必须用 `_tube` 画：`_ring` 是**水平椭圆**，而袖管截面是
    # 沿手臂方向倾斜的 —— 两者不重合时压边会戳出袖管，侧视是腰侧一块蓝色横板。
    d = cuff - mid
    d = d / max(1e-9, np.linalg.norm(d))
    v, f = _tube([cuff - d * 0.0125, cuff + d * 0.0040],
                 [ARM_R0 * 1.262, ARM_R0 * 1.238], seg=16,
                 cap0=False, cap1=False, squash=0.90)
    out.append((v, f, "blue"))
    # 深蓝护臂（小臂）从袖口里伸出来，收回到腰侧
    v, f = _tube([cuff, wri], [ARM_R1 * 1.42, ARM_R1 * 1.02],
                 seg=14, cap0=False, squash=0.92)
    out.append((v, f, "navy"))
    # 腕口亮蓝（同样用 _tube 贴合）
    d2 = wri - cuff
    d2 = d2 / max(1e-9, np.linalg.norm(d2))
    v, f = _tube([wri - d2 * 0.0115, wri + d2 * 0.0035],
                 [ARM_R1 * 1.055, ARM_R1 * 1.030], seg=14,
                 cap0=False, cap1=False, squash=0.92)
    out.append((v, f, "blue"))
    # 手：接在腕上（不是浮空球），略扁、略向前
    hc = wri + np.array([0.0, -0.014, 0.004])
    v, f = _ellipsoid(0.0155, 0.0185, 0.0145, seg=12, ring=10)
    vv = v + np.array([hc[0], hc[1], hc[2]])
    out.append((vv, f, "skin"))
    return out


# =====================================================================
# 全身装配
# =====================================================================
def _build_chunks(pose):
    chunks = []
    d = pose.get("_dir", "down")
    tail = pose.get("tail", 0.0)
    chunks += _legs(pose["leg_l"], pose["leg_r"], pose["lift_l"], pose["lift_r"])
    chunks += _inner_skirt(tail)
    chunks += _robe_skirt(tail)
    chunks += _torso()
    chunks += _belt()
    v, f = _tube([(0.0, Y_NECK - 0.026, 0.0), (0.0, Y_SHOULDER + 0.004, 0.0)],
                 [0.0295, 0.0385], seg=12, cap0=False)
    chunks.append((v, f, "skin_d"))
    chunks += _arm(-1.0, pose["arm_l"])
    chunks += _arm(1.0, pose["arm_r"])
    v, f = _ellipsoid(R_HEAD_X, R_HEAD_Y, R_HEAD_Z, seg=26, ring=18, cy=Y_HEAD_C)
    chunks.append((v, f, "skin"))
    v, f = _hair_shell(d)
    chunks.append((v, f, "hair"))
    chunks += _nape_hair()
    v, f = _ponytail(tail)
    chunks.append((v, f, "hair"))
    chunks += _sideburns()
    chunks += _bangs()
    chunks += _front_locks(tail)
    chunks += _bun()
    chunks += _face_parts(d)
    return chunks


# =====================================================================
# 光栅化
# =====================================================================
def _rotate_y(V, ang):
    c, s = math.cos(ang), math.sin(ang)
    R = np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])
    return V @ R.T


# =====================================================================
# 立绘 albedo 投影（贴图）
# =====================================================================
P_TEX = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "godot", "assets", "portrait", "shenqingya.png")
P_HAIR_TOP = 60.0        # 立绘发顶（source px）
P_CHIN_TOP = 170.0       # 立绘下巴
P_FACE_AXIS = 146.0      # 立绘脸轴
P_TEX_BOT = 434.0        # 立绘实色下缘（再往下是淡出）
_por_cache = {}


def _por_tex():
    """立绘 RGBA（float 0..1）+ 有效掩码。alpha 硬化，去淡出。"""
    if "t" in _por_cache:
        return _por_cache["t"], _por_cache["m"]
    im = Image.open(P_TEX).convert("RGBA")
    a = np.array(im).astype(np.float64) / 255.0
    rgb = a[:, :, :3]
    al = a[:, :, 3]
    m = al >= 0.16
    _por_cache["t"] = rgb
    _por_cache["m"] = m
    return rgb, m


def _por_refl():
    """立绘的**反射率**（去光照后的底色）：rgb / 模糊亮度**TEX_DELIGHT_POW。

    画师的明暗是按「正面 + 侧上来光」画的；三维渲染的自有光照若再叠一次，
    两层明暗互相打架，人物就成了一张贴图。这里先把立绘的**低频明暗**除掉
    （只除模糊后的亮度，保住衣纹/发丝/铆钉这些高频细节），三维法线的光照
    才能重新成为明暗的唯一来源。
    """
    if "r" in _por_cache:
        return _por_cache["r"], _por_cache["m"]
    rgb, m = _por_tex()
    lum = rgb[:, :, 0] * 0.299 + rgb[:, :, 1] * 0.587 + rgb[:, :, 2] * 0.114
    lo = lum * 255.0
    bl = Image.fromarray(np.clip(lo, 0.0, 255.0).astype(np.uint8), "L")
    bl = bl.filter(ImageFilter.GaussianBlur(TEX_DELIGHT_R))
    base = np.maximum(np.asarray(bl).astype(np.float64) / 255.0, 0.16)
    k = base ** TEX_DELIGHT_POW
    refl = rgb / k[:, :, None]
    # 归一：让有效区的平均反射率落在 1.0 附近，光照范围（AMB..AMB+D_KEY）
    # 才能直接对应到「正常亮度」
    mean = float(refl[m].mean()) if m.any() else 1.0
    refl = np.clip(refl / max(1e-6, mean) * TEX_MEAN, 0.0, 1.55)
    _por_cache["r"] = refl
    return refl, m


def _por_halfw():
    """立绘每一行的 alpha 半宽（source px）。包裹贴图靠它算 u 的真实范围。"""
    if "hw" in _por_cache:
        return _por_cache["hw"]
    _rgb, m = _por_tex()
    th = m.shape[0]
    hw = np.zeros(th, dtype=np.float64)
    for y in range(th):
        idx = np.nonzero(m[y])[0]
        if len(idx) >= 2:
            hw[y] = float(idx.max() - idx.min() + 1) * 0.5
    valid = hw > 0.5
    if valid.any():
        first = int(np.argmax(valid))
        last = int(len(valid) - 1 - np.argmax(valid[::-1]))
        hw[:first] = hw[first]
        hw[last + 1:] = hw[last]
    _por_cache["hw"] = hw
    return hw


def _por_wrap(ys_px, LX, LZ, scale, base_y, bob, fold=True):
    """按**身体局部方位角**把立绘包到身体上，返回 (rgb, valid)，形状同 ys_px。

    ys_px : 这些像素的**绝对屏幕行号**（2D，浮点）
    LX/LZ : 这些像素的**未旋转**局部坐标（2D）—— 关键。用旋转后的世界
            坐标就会退化成「永远看正面」，也就是纸片人。
    """
    tex, tmask = _por_tex()
    if USE_DELIGHT:
        refl, _m2 = _por_refl()
    else:
        refl = tex
    halfw = _por_halfw()
    th, tw = tmask.shape
    s = (P_CHIN_TOP - P_HAIR_TOP) / max(1e-6, (Y_TOP - Y_CHIN) * scale)
    py_top = base_y - (Y_TOP + bob) * scale
    v = P_HAIR_TOP + (ys_px - py_top) * s
    iv = np.rint(v).astype(np.int64)
    ok_v = (iv >= 0) & (iv < th)
    ivc = np.clip(iv, 0, th - 1)
    ang = np.arctan2(LX, LZ)
    hw_row = halfw[ivc]
    # ★ 角度线性映射（不是 sin！）：正交投影下 u ∝ θ 才有前缩，才读作"绕过去"。
    #   sin(θ) 会让 u ∝ 屏幕横坐标 = 一张平面贴纸平铺在轮廓里 = 纸片人。
    t = ang / (math.pi * 0.5)
    at = np.abs(t)
    if fold:
        t = np.where(at <= 1.0, t, np.sign(t) * (2.0 - np.minimum(at, 2.0)))
    else:
        t = np.clip(t, -1.0, 1.0)
    u = P_FACE_AXIS + t * hw_row * TEX_WRAP_GAIN
    iu = np.rint(u).astype(np.int64)
    ok_u = (iu >= 0) & (iu < tw)
    iuc = np.clip(iu, 0, tw - 1)
    flat = (ivc * tw + iuc).ravel()
    rgb = refl.reshape(-1, 3)[flat].reshape(ivc.shape + (3,))
    valid = (ok_v & ok_u & np.broadcast_to(tmask.reshape(-1)[flat].reshape(ivc.shape),
                                           ivc.shape))
    if not fold:
        # 头/脸：只有前半球有图案，其余退回程序化发色/肤色
        valid = valid & (at <= 1.0)
    # ★ 立绘底部是 alpha 淡出。二值切换（valid 假就整片切兜底色）会在袍摆上
    #   留一条水平硬边，读作「围了条围裙」。这里给一个软覆盖率：
    #   P_TEX_BOT 之上 34 行内 1 → 0，着色时与兜底色线性混合。
    fade = np.clip((P_TEX_BOT - 34.0 - v) / 34.0, 0.0, 1.0)
    wgt = np.where(valid, fade, 0.0)
    return rgb, valid, wgt


def _por_albedo(Wd, Hd, cx, base_y, scale, bob, hor=1.0, mirror=False, shift=0.0):
    """按「等头高 + 同脸轴」把立绘投到渲染画面上，返回 (rgb, valid)。

    hor 是**横向单独倍率**：
      - 正面 1.0（立绘原比例）
      - 侧视 1.42（剪影比正面窄 ~34%，把整张立绘压进去读作 3/4 侧转；
        不压的话正面脸会原样硬贴在侧面轮廓里，一眼假）
    mirror 用于背视：衣纹水平翻转才符合「从背后看」的走向。
    """
    """按「等头高 + 同脸轴」把立绘投到渲染画面上，返回 (rgb, valid)。"""
    tex, tmask = (_por_refl() if USE_DELIGHT else _por_tex())
    th, tw = tmask.shape
    s = (P_CHIN_TOP - P_HAIR_TOP) / max(1e-6, (Y_TOP - Y_CHIN) * scale)
    sx = s * hor
    px_shift = shift * hor          # shift 以「未压缩的源像素」计，压缩后同比
    py_top = base_y - (Y_TOP + bob) * scale
    xs = (np.arange(Wd, dtype=np.float64) + 0.5)
    ys = (np.arange(Hd, dtype=np.float64) + 0.5)
    u = P_FACE_AXIS + px_shift + (xs - cx) * sx
    if mirror:
        u = 2.0 * P_FACE_AXIS - u
    v = P_HAIR_TOP + (ys - py_top) * s
    iu = np.rint(u).astype(np.int64)
    iv = np.rint(v).astype(np.int64)
    ok_u = (iu >= 0) & (iu < tw)
    ok_v = (iv >= 0) & (iv < th)
    iuc = np.clip(iu, 0, tw - 1)
    ivc = np.clip(iv, 0, th - 1)
    rgb = tex[ivc][:, iuc]
    valid = (ok_v[:, None] & ok_u[None, :]) & tmask[ivc][:, iuc]
    return rgb, valid


def _light_basis():
    """主光的正交光空间基。返回 (ax, ay, L)。"""
    L = np.array(L_KEY, dtype=np.float64)
    L = L / max(1e-9, np.linalg.norm(L))
    up = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    ax = np.cross(L, up)
    if np.linalg.norm(ax) < 1e-6:
        ax = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    ax = ax / np.linalg.norm(ax)
    ay = np.cross(ax, L)
    return ax, ay, L


def _shadow_map(V, F, ax, ay, L):
    """从主光方向渲染深度图。返回 (depth, res, cx, S)，光坐标见 `_light_uv`。"""
    lu = V @ ax
    lv = V @ ay
    ld = V @ L
    ext = max(float(np.abs(lu).max()), float(np.abs(lv).max()), 1e-3) * 1.10
    res = SHADOW_RES
    S = (res * 0.5) / ext
    cx = res * 0.5
    lx = cx + lu * S
    ly = cx - lv * S
    depth = np.full((res, res), -1e18, dtype=np.float64)
    for t in range(len(F)):
        a, b, c = F[t]
        x0, y0, x1, y1, x2, y2 = lx[a], ly[a], lx[b], ly[b], lx[c], ly[c]
        minx = int(max(0, math.floor(min(x0, x1, x2))))
        maxx = int(min(res - 1, math.ceil(max(x0, x1, x2))))
        miny = int(max(0, math.floor(min(y0, y1, y2))))
        maxy = int(min(res - 1, math.ceil(max(y0, y1, y2))))
        if minx > maxx or miny > maxy:
            continue
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(area) < 1e-9:
            continue
        xs = np.arange(minx, maxx + 1, dtype=np.float64) + 0.5
        ys = np.arange(miny, maxy + 1, dtype=np.float64) + 0.5
        X, Y = np.meshgrid(xs, ys)
        w0 = ((x1 - X) * (y2 - Y) - (x2 - X) * (y1 - Y)) / area
        w1 = ((x2 - X) * (y0 - Y) - (x0 - X) * (y2 - Y)) / area
        w2 = 1.0 - w0 - w1
        ins = (w0 >= -0.0005) & (w1 >= -0.0005) & (w2 >= -0.0005)
        if not ins.any():
            continue
        dd = w0 * ld[a] + w1 * ld[b] + w2 * ld[c]
        sub = depth[miny:maxy + 1, minx:maxx + 1]
        np.maximum(sub, np.where(ins, dd, -1e18), out=sub)
        depth[miny:maxy + 1, minx:maxx + 1] = sub
    return depth, res, cx, S


def _ao_samples(r_px):
    """一圈采样偏移。返回 [-1, 1] 归一方向 × 半径，四舍五入到整像素。"""
    out = []
    for i in range(AO_SAMPLES):
        a = 2.0 * math.pi * i / AO_SAMPLES
        dx = int(round(math.cos(a) * r_px))
        dy = int(round(math.sin(a) * r_px))
        if dx or dy:
            out.append((dx, dy))
    return out


def _ssao(zbuf, abuf, ss):
    """屏幕空间环境光遮蔽：返回 0..1 的遮蔽量（越大越暗）。

    做法：对每个像素，沿 N 个方向、两个半径各取一个邻居，看它是否比本像素
    **更靠近相机**（本渲染器 zbuf 里 z 越大越近）。越近、差越多 → 遮挡越重。
    这种「接触线变暗」正是人眼读厚度最依赖的线索。
    """
    if not AO_ON:
        return None
    valid = abuf > 0.5
    z = np.where(valid, zbuf, -1e9)
    occ = np.zeros_like(z)
    cnt = 0
    for r_px, w in ((AO_RADIUS_PX * ss, 1.0), (AO_RADIUS2_PX * ss, 0.85)):
        for dx, dy in _ao_samples(r_px):
            zs = np.roll(np.roll(z, dy, axis=0), dx, axis=1)
            d = (zs - z) - AO_BIAS
            occ += w * np.clip(d / AO_DEPTH_SCALE, 0.0, 1.0)
            cnt += w
    occ /= max(1e-9, cnt)
    # 只对「前面有厚度」的情况生效；细线/边缘不压暗
    occ = np.clip(occ * 1.10, 0.0, 1.0) * valid
    return occ


def _style_pass(img):
    """把渲染结果压到与场景一致的视觉语言：粗黑描边 + 高饱和平涂。

    场景（梧桐村）与 NPC（阿禾/老铁）是「粗黑描边 + 高饱和平涂」的像素风；
    三维渲染出来的主角没有描边、饱和度只有一半、高光也不够亮 —— 放在一起
    像后期贴上去的另一个美术管线。这里做一次统一：

    1. 描边：alpha 形态学取环带（外扩 1px、内蚀 OUTLINE_PX），
       按 OUTLINE_MIX 与本体色混合 —— 纯黑描边在暖石板上会显脏。
    2. 饱和度：STYLE_SAT 把 0.18 提到 ≈0.33（NPC 实测值）。
    3. 对比度 + 轻微提亮：NPC 亮度 p95≈200，原位图只有 141。

    在 192×240 的最终帧上做（不是 ss 超采样空间），成本低且描边宽度可控。
    """
    arr = np.asarray(img).astype(np.float64) / 255.0
    rgb = arr[:, :, :3].copy()
    al = arr[:, :, 3].copy()

    if STYLE_ON:
        lum = rgb[:, :, 0] * 0.299 + rgb[:, :, 1] * 0.587 + rgb[:, :, 2] * 0.114
        l3 = lum[:, :, None]
        rgb = l3 + (rgb - l3) * STYLE_SAT
        rgb = (rgb - 0.5) * STYLE_CONTRAST + 0.5 + STYLE_LIFT
        rgb = np.clip(rgb, 0.0, 1.0)

    if SKIN_LIFT_ON:
        rr_, gg_, bb_ = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
        # 暖色 + 中等以上亮度 + 红明显高于蓝 = 皮肤
        warm = (rr_ - bb_ > 0.10) & (rr_ - gg_ > 0.02)
        bright = rr_ > 0.32
        sk = warm & bright & (al > 0.5)
        if sk.any():
            for c in range(3):
                rgb[:, :, c] = np.where(
                    sk, rgb[:, :, c] + (1.0 - rgb[:, :, c]) * SKIN_LIFT, rgb[:, :, c])
            rgb = np.clip(rgb, 0.0, 1.0)

    if OUTLINE_ON:
        solid = (al > 0.30).astype(np.uint8) * 255
        m = Image.fromarray(solid)
        # 外扩 1px（让描边压在轮廓外侧，不啃掉本体）
        outer = np.asarray(m.filter(ImageFilter.MaxFilter(3))) > 128
        # 内蚀 OUTLINE_PX
        k = OUTLINE_PX * 2 + 1
        inner = np.asarray(m.filter(ImageFilter.MinFilter(k))) > 128
        ring = outer & ~inner
        ring &= (al > 0.02) | outer      # 只在有内容附近描，避免四周出现方框
        if ring.any():
            oc = np.array(OUTLINE_COLOR, dtype=np.float64)
            rgb[ring] = rgb[ring] * (1.0 - OUTLINE_MIX) + oc * OUTLINE_MIX
            al[ring] = 1.0

    out = np.zeros_like(arr)
    out[:, :, :3] = rgb
    out[:, :, 3] = al
    return Image.fromarray((out * 255.0 + 0.5).astype(np.uint8), "RGBA")


def render_frame(pose, direction, ss=SS):
    Wd, Hd = FW * ss, FH * ss
    V, F, mats, fmat = _merge(_build_chunks(dict(pose, _dir=direction)))
    if len(F) == 0:
        return Image.new("RGBA", (Wd, Hd), (0, 0, 0, 0))
    ang = {"down": 0.0, "left": -math.pi / 2, "right": math.pi / 2, "up": math.pi}[direction]
    VL0 = V.copy()          # ★ 未旋转局部坐标：包裹贴图必须用它算方位角
    V = _rotate_y(V, ang)
    V = V + np.array([0.0, pose.get("bob", 0.0), 0.0])

    scale = ORTHO * ss
    cx = Wd * 0.5
    base_y = Hd - (Hd - ORTHO * ss) * 0.5
    PX = cx + V[:, 0] * scale
    PY = base_y - V[:, 1] * scale
    PZ = V[:, 2]

    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    ln = np.linalg.norm(fn, axis=1)
    ln[ln < 1e-12] = 1.0
    fn = fn / ln[:, None]
    vn = np.zeros_like(V)
    for k in range(3):
        np.add.at(vn, F[:, k], fn)
    ln2 = np.linalg.norm(vn, axis=1)
    ln2[ln2 < 1e-12] = 1.0
    vn = vn / ln2[:, None]

    color = np.zeros((Hd, Wd, 3), dtype=np.float64)
    zbuf = np.full((Hd, Wd), -1e9, dtype=np.float64)
    abuf = np.zeros((Hd, Wd), dtype=np.float64)

    # 立绘贴图只用于正面 / 侧面（背面是头发与后襟，用程序化色更干净）
    alb_skip = TEX_SKIP_ALWAYS if USE_POR_TEX else frozenset()
    if USE_POR_TEX and TEX_WRAP and direction == "up":
        alb_skip = TEX_SKIP_UP | TEX_SKIP_ALWAYS
    if USE_POR_TEX and not TEX_WRAP:
        if direction == "up":
            alb, alb_ok = _por_albedo(Wd, Hd, cx, base_y, scale,
                                      pose.get("bob", 0.0),
                                      hor=TEX_HOR_UP, mirror=True)
            # ★ 背视整个头都退回程序化色：只跳 hair 不够，skin 会把正面脸
            #   投到后脑勺上，变成一块深色残影。
            alb_skip = TEX_SKIP_UP
        elif direction == "down":
            alb, alb_ok = _por_albedo(Wd, Hd, cx, base_y, scale,
                                      pose.get("bob", 0.0))
        else:
            # 侧视：轻微横向压缩 + 横向偏移，让脸落向行进方向
            sg = 1.0 if direction == "left" else -1.0
            alb, alb_ok = _por_albedo(Wd, Hd, cx, base_y, scale,
                                      pose.get("bob", 0.0),
                                      hor=TEX_HOR_SIDE,
                                      shift=sg * TEX_SHIFT_SIDE)
    else:
        alb, alb_ok = None, None

    # 垂直环境梯度：按**屏幕行**算（比按顶点算便宜且连续，不会有分块感）
    grad_y = np.linspace(0.0, 1.0, Hd, dtype=np.float64)[:, None]
    amb_grad = AMB_GRAD_BOT + (AMB_GRAD_TOP - AMB_GRAD_BOT) * (1.0 - grad_y)

    if SHADOW_ON:
        _ax, _ay, _L = _light_basis()
        _smap, _sres, _scx, _sS = _shadow_map(V, F, _ax, _ay, _L)
        VLX = _scx + (V @ _ax) * _sS
        VLY = _scx - (V @ _ay) * _sS
        VLD = V @ _L
    else:
        _smap = None

    hx, hy, hz = L_KEY[0], L_KEY[1], L_KEY[2] + 1.0
    hl = math.sqrt(hx * hx + hy * hy + hz * hz)
    hx, hy, hz = hx / hl, hy / hl, hz / hl

    for t in range(len(F)):
        a, b, c = F[t]
        x0, y0 = PX[a], PY[a]
        x1, y1 = PX[b], PY[b]
        x2, y2 = PX[c], PY[c]
        minx = int(max(0, math.floor(min(x0, x1, x2))))
        maxx = int(min(Wd - 1, math.ceil(max(x0, x1, x2))))
        miny = int(max(0, math.floor(min(y0, y1, y2))))
        maxy = int(min(Hd - 1, math.ceil(max(y0, y1, y2))))
        if minx > maxx or miny > maxy:
            continue
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(area) < 1e-9:
            continue
        xs = np.arange(minx, maxx + 1, dtype=np.float64) + 0.5
        ys = np.arange(miny, maxy + 1, dtype=np.float64) + 0.5
        X, Y = np.meshgrid(xs, ys)
        w0 = ((x1 - X) * (y2 - Y) - (x2 - X) * (y1 - Y)) / area
        w1 = ((x2 - X) * (y0 - Y) - (x0 - X) * (y2 - Y)) / area
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -0.0005) & (w1 >= -0.0005) & (w2 >= -0.0005)
        if not inside.any():
            continue
        zz = w0 * PZ[a] + w1 * PZ[b] + w2 * PZ[c]
        sub_z = zbuf[miny:maxy + 1, minx:maxx + 1]
        m = inside & (zz > sub_z)
        if not m.any():
            continue
        nx = w0 * vn[a, 0] + w1 * vn[b, 0] + w2 * vn[c, 0]
        ny = w0 * vn[a, 1] + w1 * vn[b, 1] + w2 * vn[c, 1]
        nz = w0 * vn[a, 2] + w1 * vn[b, 2] + w2 * vn[c, 2]
        nl = np.sqrt(nx * nx + ny * ny + nz * nz)
        nl[nl < 1e-9] = 1.0
        nx, ny, nz = nx / nl, ny / nl, nz / nl
        flip = nz < 0.0
        nx = np.where(flip, -nx, nx)
        ny = np.where(flip, -ny, ny)
        nz = np.where(flip, -nz, nz)

        mt = MAT[mats[fmat[t]]]
        base = mt["c"]
        dk = np.clip(nx * L_KEY[0] + ny * L_KEY[1] + nz * L_KEY[2], 0.0, 1.0)
        if _smap is not None:
            # 逐像素插值光空间坐标 → 查深度图 → PCF 软化 → 衰减主光
            slx = w0 * VLX[a] + w1 * VLX[b] + w2 * VLX[c]
            sly = w0 * VLY[a] + w1 * VLY[b] + w2 * VLY[c]
            sld = w0 * VLD[a] + w1 * VLD[b] + w2 * VLD[c]
            ix = np.rint(slx).astype(np.int64)
            iy = np.rint(sly).astype(np.int64)
            lit = np.zeros(slx.shape, dtype=np.float64)
            nb = 0
            for oy in range(-SHADOW_SOFT, SHADOW_SOFT + 1):
                for ox in range(-SHADOW_SOFT, SHADOW_SOFT + 1):
                    xx = np.clip(ix + ox, 0, _sres - 1)
                    yy = np.clip(iy + oy, 0, _sres - 1)
                    ref = _smap[yy, xx]
                    lit += (sld >= ref - SHADOW_BIAS).astype(np.float64)
                    nb += 1
            lit /= float(nb)
            dk = dk * (1.0 - SHADOW_STRENGTH * (1.0 - lit))
        df = np.clip(nx * L_FILL[0] + ny * L_FILL[1] + nz * L_FILL[2], 0.0, 1.0)
        sp = np.clip(nx * hx + ny * hy + nz * hz, 0.0, 1.0) ** mt["shin"] * mt["spec"]
        rim = (1.0 - np.clip(nz, 0.0, 1.0)) ** 3.0 * mt["rim"]
        g_sub = amb_grad[miny:maxy + 1, 0][:, None]
        # ★ 必须与贴图分支同一个曝光口径（都乘 TEX_GAIN）。
        #   只给贴图乘、兜底不乘，兜底区就会亮 1/0.70 倍 ——
        #   立绘是半身像，袍摆下半截恰好全在兜底区，于是成了一条亮带。
        lum = (AMB + D_KEY * dk + D_FILL * df + mt["emis"]) * TEX_GAIN * g_sub

        # ── 第 1 段：决定这个像素的 albedo（反射率），不带任何明暗 ──────────
        #   wrap   ：圆柱包裹，按身体局部方位角取立绘像素（图案跟着身体转）
        #   alb    ：旧的屏幕投影（TEX_WRAP=False 时用来对照）
        #   albedo ：都不是（背视的头发/皮肤等），退回程序化纯色
        has_alb = False
        use = None
        if USE_POR_TEX and TEX_WRAP and mats[fmat[t]] not in alb_skip:
            lx_p = w0 * VL0[a, 0] + w1 * VL0[b, 0] + w2 * VL0[c, 0]
            ly_p = w0 * VL0[a, 1] + w1 * VL0[b, 1] + w2 * VL0[c, 1]
            lz_p = w0 * VL0[a, 2] + w1 * VL0[b, 2] + w2 * VL0[c, 2]
            w_rgb, w_ok, w_wgt = _por_wrap(Y, lx_p, lz_p, scale, base_y,
                                           pose.get("bob", 0.0),
                                           fold=(mats[fmat[t]] not in TEX_NOFOLD))
            ar = w_rgb[:, :, 0]
            ag = w_rgb[:, :, 1]
            ab = w_rgb[:, :, 2]
            use = w_ok
            mix = w_wgt
            has_alb = True
            # ★ 立绘是半身像，袍摆下半截没有贴图（valid=False）。
            #   那里几何上虽有 6 道纵向褶皱（SKIRT_PLEAT），但没有高频细节，
            #   160px 下仍读作一整块纯色 = 「围了条围裙」。
            #   按与几何褶皱同相位的方位角正弦补一层明暗，读数才连贯。
            _pth = np.arctan2(lz_p, lx_p)
            pl_mod = 1.0 + PLEAT_SHADE * np.sin(SKIRT_PLEAT_N * _pth)
        elif alb is not None:
            ar = alb[miny:maxy + 1, minx:maxx + 1, 0]
            ag = alb[miny:maxy + 1, minx:maxx + 1, 1]
            ab = alb[miny:maxy + 1, minx:maxx + 1, 2]
            use = alb_ok[miny:maxy + 1, minx:maxx + 1]
            if alb_skip and mats[fmat[t]] in alb_skip:
                use = np.zeros_like(use)
            mix = use.astype(np.float64)
            has_alb = True

        # ── 第 2 段：统一着色 ──────────────────────────────────────────────
        #   有 albedo：反射率 × 我们自己按法线算的满对比光照（贴图只给颜色，
        #             明暗完全由几何决定 —— 这是「纸片人」的正解）
        #   无 albedo：程序化色 × (环境 + 主光 + 补光)
        if has_alb:
            dlit = (AMB + D_KEY * dk + D_FILL * df + mt["emis"]) * TEX_GAIN * g_sub
            # 无贴图处（袍摆下半截）套用褶皱明暗；有贴图处画师已画衣纹，不叠加。
            _pl = np.where(use, 1.0, pl_mod)
            # ★ 按 mix 软混合：贴图色（我们自己打光）× mix + 材质色 × (1-mix)。
            #   立绘底部淡出段因此是渐变，不是一条水平硬边。
            _m = mix
            br = ar * dlit * _m + base[0] * lum * _pl * (1.0 - _m)
            bg = ag * dlit * _m + base[1] * lum * _pl * (1.0 - _m)
            bb = ab * dlit * _m + base[2] * lum * _pl * (1.0 - _m)
            spn = np.where(use, sp * TEX_SPEC, sp)
        else:
            br = bg = bb = base[0] * lum
            br = base[0] * lum
            bg = base[1] * lum
            bb = base[2] * lum
            spn = sp
        r = np.clip(br + spn + rim * RIM_COLOR[0], 0.0, 1.0)
        g = np.clip(bg + spn + rim * RIM_COLOR[1], 0.0, 1.0)
        bl = np.clip(bb + spn + rim * RIM_COLOR[2], 0.0, 1.0)

        sel = m
        sub_c = color[miny:maxy + 1, minx:maxx + 1]
        sub_c[sel, 0] = r[sel]
        sub_c[sel, 1] = g[sel]
        sub_c[sel, 2] = bl[sel]
        sub_z[sel] = zz[sel]
        sub_a = abuf[miny:maxy + 1, minx:maxx + 1]
        sub_a[sel] = 1.0
        zbuf[miny:maxy + 1, minx:maxx + 1] = sub_z
        color[miny:maxy + 1, minx:maxx + 1] = sub_c
        abuf[miny:maxy + 1, minx:maxx + 1] = sub_a

    if TONE_ON:
        # Reinhard 变体：x*(1+x/w²)/(1+x)，w 为滚降白点
        w2 = TONE_WHITE * TONE_WHITE
        color = color * (1.0 + color / w2) / (1.0 + color)

    occ = _ssao(zbuf, abuf, ss)
    if occ is not None:
        # 遮蔽按「乘性」衰减：白袍被压到 0.7 仍读作白，黑发压到 0.7 几乎没变化
        # —— 这符合人眼对暗部的敏感度，也不会把画面压脏。
        shade = 1.0 - AO_STRENGTH * occ
        color *= shade[:, :, None]

    rgba = np.zeros((Hd, Wd, 4), dtype=np.uint8)
    rgba[:, :, :3] = (color * 255.0 + 0.5).astype(np.uint8)
    rgba[:, :, 3] = (abuf * 255.0 + 0.5).astype(np.uint8)
    big = Image.fromarray(rgba, "RGBA")
    return _style_pass(big.resize((FW, FH), Image.LANCZOS))


# =====================================================================
# 动作
# =====================================================================
# (arm_l, arm_r, leg_l, leg_r, lift_l, lift_r, bob, tail)
WALK_POSES = [
    (-0.40, 0.40, 0.44, -0.44, 0.00, 0.30, -0.005, 0.55),
    (-0.12, 0.12, 0.15, -0.15, 0.00, 0.10, 0.000, 0.10),
    (0.40, -0.40, -0.44, 0.44, 0.30, 0.00, -0.005, -0.45),
    (0.12, -0.12, -0.15, 0.15, 0.10, 0.00, 0.000, -0.10),
]
RUN_POSES = [
    (-0.70, 0.70, 0.76, -0.76, 0.00, 0.56, -0.010, 1.10),
    (-0.34, 0.34, 0.38, -0.38, 0.00, 0.30, 0.004, 0.35),
    (0.10, -0.10, -0.12, 0.12, 0.56, 0.00, 0.012, -0.40),
    (0.70, -0.70, -0.76, 0.76, 0.56, 0.00, -0.010, -1.00),
    (0.34, -0.34, -0.38, 0.38, 0.30, 0.00, 0.004, -0.30),
    (-0.10, 0.10, 0.12, -0.12, 0.00, 0.56, 0.012, 0.40),
]


def pose_of(vals):
    arm_l, arm_r, leg_l, leg_r, lift_l, lift_r, bob, tail = vals
    return dict(arm_l=arm_l, arm_r=arm_r, leg_l=leg_l, leg_r=leg_r,
                lift_l=lift_l, lift_r=lift_r, bob=bob, tail=tail)


def build_sheet():
    sheet = Image.new("RGBA", (FW * COLS, FH * ROWS), (0, 0, 0, 0))
    for r, d in enumerate(DIRS):
        for c in range(COLS):
            fr = render_frame(pose_of(WALK_POSES[c % len(WALK_POSES)]), d)
            sheet.alpha_composite(fr, (c * FW, r * FH))
    return sheet


def build_run_sheet():
    sheet = Image.new("RGBA", (FW * RUN_COLS, FH * ROWS), (0, 0, 0, 0))
    for r, d in enumerate(DIRS):
        for c in range(RUN_COLS):
            fr = render_frame(pose_of(RUN_POSES[c % len(RUN_POSES)]), d)
            sheet.alpha_composite(fr, (c * FW, r * FH))
    return sheet


def _font(size):
    for p in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc",
              r"C:\Windows\Fonts\simhei.ttf"):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def portrait_upper(k):
    """立绘上身缩到给定比例，用于并排对照（只用于预览，不进资产）。"""
    im = Image.open(PORTRAIT).convert("RGBA")
    a = np.array(im)
    al = a[:, :, 3].astype(np.float32)
    a[:, :, 3] = (np.clip((al - 40.0) / 160.0, 0.0, 1.0) * 255.0).astype(np.uint8)
    im = Image.fromarray(a, "RGBA")
    up = im.crop((0, 60, 400, 434))
    w = max(1, int(round(up.size[0] * k)))
    h = max(1, int(round(up.size[1] * k)))
    return up.resize((w, h), Image.LANCZOS)


def real160(img):
    bb = img.getbbox()
    if bb is None:
        return img.copy()
    c = img.crop(bb)
    hh = 160
    ww = max(1, int(round(c.size[0] * hh / max(1, c.size[1]))))
    return c.resize((ww, hh), Image.LANCZOS)


def preview():
    frames = {d: render_frame(pose_of(WALK_POSES[0]), d) for d in DIRS}
    Z, pad = 4, 8
    head1x = 170.0 - 60.0
    k = (R_HEAD_Y * 2.0 * ORTHO) / head1x
    up = portrait_upper(k)
    cells = [(d, frames[d].resize((FW * Z, FH * Z), Image.LANCZOS)) for d in DIRS]
    cells.append(("portrait", up.resize((up.size[0] * Z, up.size[1] * Z), Image.LANCZOS)))
    W = sum(c[1].size[0] for c in cells) + pad * (len(cells) + 1)
    H = max(c[1].size[1] for c in cells) + pad * 2 + 20
    board = Image.new("RGBA", (W, H), (28, 28, 32, 255))
    dr = ImageDraw.Draw(board)
    x = pad
    for title, im2 in cells:
        board.alpha_composite(im2, (x, pad + 20))
        dr.text((x + 2, 3), title, fill=(255, 236, 140, 255), font=_font(14))
        x += im2.size[0] + pad
    board.save(os.path.join(APP, "_hd2_preview.png"))

    r160 = [real160(frames[d]) for d in DIRS]
    Z2 = 5
    cells2 = [(d, r.resize((r.size[0] * Z2, r.size[1] * Z2), Image.NEAREST))
              for d, r in zip(DIRS, r160)]
    W2 = sum(c[1].size[0] for c in cells2) + pad * (len(cells2) + 1)
    H2 = max(c[1].size[1] for c in cells2) + pad * 2 + 20
    b2 = Image.new("RGBA", (W2, H2), (28, 28, 32, 255))
    d2 = ImageDraw.Draw(b2)
    x = pad
    for title, im2 in cells2:
        b2.alpha_composite(im2, (x, pad + 20))
        d2.text((x + 2, 3), title + " @160px", fill=(160, 236, 255, 255), font=_font(14))
        x += im2.size[0] + pad
    b2.save(os.path.join(APP, "_hd2_real160.png"))

    fr = frames["down"]
    bb = fr.getbbox()
    print("down bbox=%s  W=%d H=%d aspect=%.3f" %
          (bb, bb[2] - bb[0], bb[3] - bb[1],
           (bb[2] - bb[0]) / max(1, bb[3] - bb[1])))
    print("saved _hd2_preview.png / _hd2_real160.png")


def main(argv):
    if "--preview" in argv:
        preview()
        return 0
    sheet = build_sheet()
    run = build_run_sheet()
    if not os.path.isdir(OUT_DIR):
        os.makedirs(OUT_DIR)
    p1 = os.path.join(OUT_DIR, "player_shenqingya.png")
    p2 = os.path.join(OUT_DIR, "player_shenqingya_run.png")
    sheet.save(p1)
    run.save(p2)
    print("saved %s (%d, %d)" % (p1, sheet.size[0], sheet.size[1]))
    print("saved %s (%d, %d)" % (p2, run.size[0], run.size[1]))
    print("down frame bbox=%s" % (sheet.crop((0, 0, FW, FH)).getbbox(),))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
