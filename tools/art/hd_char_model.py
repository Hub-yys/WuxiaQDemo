# -*- coding: utf-8 -*-
# 【已停用 · 勿运行】这不是现役产线。现役是 `tools/art/hd_char_chibihead.py`
#   （立绘头 + 程序化 Q 版躯干，见 docs/DEVELOPMENT_LOG.md 第五之十二节）。
#   本文件保留仅供追溯：跑它会把 godot/assets/char/player_shenqingya*.png 覆盖成旧版。
"""【已停用 · 勿运行】主角三维建模（照 20×31 原版像素做的那一版）。

⚠️ 现役产线是 `hd_char_chibihead.py`（照 400×500 高清立绘 `godot/assets/portrait/shenqingya.png` 重建）。
   用户在 m12176 对这一版（及之前五版）的判决：
   > 一让你做2D HD的模型  你就做的一坨屎一样
   > 货不对版，这个跟那张高清图片哪有一点相似了，唯一相似就是被你放大的游戏原版像素

本文件技术上是成立的（自写 z-buffer 光栅化 + 曲面光照），但**造型基准选错了**：
它照的是 `out_tex/sheets/TongYong/Hero_WuDang/RUN.png` 的单帧 50×50（角色本体 20×31）像素小人
（青蓝短袍 + 2.36 头身），而用户要的是立绘那个角色（白袍交领 + 写实 5.8 头身）。
几何参数全部按错的比例写死，所以不要运行 —— 运行会用错的造型覆盖双表。

原件说明保留在下面（供追溯）。
======================================================================

主角「2D HD 建模」：真·三维网格 → 光照渲染 → 烘焙成 192×240 精灵表。

## 为什么是这条路线（用户 m11214 原话）

> 你这个是把别人的原版抄了过来放大，我要做的是2D HD的建模

前面四条路线都被否了，各自死在什么地方：

| 产线 | 做法 | 用户的判决 |
|---|---|---|
| `hdq_upscale.py` | BICUBIC 放大原像素 | 「你这只是放大」 |
| `hd_char_src.py` | Octopath 强光重绘原像素 | 「你这就是把原版抄过来放大」（本条） |
| `hd_char_hd.py` | 纯矢量重画 | 「人物还变了」 |
| `hd_char_chibi.py` | 程序化色块拼 Q 版 | 「太抽象」「还是一坨屎」 |
| `hd_char_trace.py` | 逐色域描摹 + 去阶梯 | 「把别人的原版抄了过来放大」 |

五个死法的共同点：**都是「画」——在二维平面上摆形状、填颜色**。所以无论怎么调，
出来永远是「一堆色块」，看完第一眼就知道作者没建过模。

本文件换的是根本手段：**真的建一个三维小人**。
用圆锥/胶囊/椭球拼出人体的块面（头、颈、胸、腰、裙、四肢、袖、靴、马尾），
给每个面算法线，然后用一个真正的光栅化器（z-buffer + 逐像素法线插值）
按「主光 + 补光 + 环境 + 边缘光 + 高光」算色。
渲染出来的是**曲面上的连续明暗**，不是色块拼贴 —— 这就是「建模」和「画」的区别。

渲染 4 个朝向 × 走 4 帧 / 跑 6 帧，各自 4× 超采样抗锯齿，烘焙成：
    godot/assets/char/player_shenqingya.png      768×960   4 列 × 4 行，单帧 192×240
    godot/assets/char/player_shenqingya_run.png 1152×960   6 列 × 4 行，单帧 192×240
行序 down / left / right / up；帧底不烘焙地面阴影（运行时 `player.gd:_make_shadow()` 画）。

## 身份特征（来自原作 `out_tex/sheets/TongYong/Hero_WuDang/RUN.png` 的实测调色板）
黑发（#181818）+ 高马尾 + 浅青白发带（#ADD0D6/#EAFAFD）、青蓝短袍（#23799F）、
深蓝暗部（#113257）、亮青蓝滚边（#1CA5E1）、浅青下摆（#D0E5ED）、
红袖口护腕（#7F2B1D）、暖棕肤色（#F9C999/#D98948）、深色靴。
这些颜色一个都不许换 —— 换了就不是沈青崖了。

## 用法
    python tools/art/hd_char_model.py --preview    # 只出对照图，不写双表
    python tools/art/hd_char_model.py              # 出双表
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT_DIR = os.path.join(APP, "godot", "assets", "char")
PORTRAIT = os.path.join(APP, "godot", "assets", "portrait", "shenqingya.png")
SRC_SHEET = os.path.join(APP, "out_tex", "sheets", "TongYong", "Hero_WuDang", "RUN.png")

FW, FH = 192, 240
COLS, ROWS = 4, 4
RUN_COLS = 6
DIRS = ("down", "left", "right", "up")

SS = 4                  # 超采样倍数（渲染 768×960 再 LANCZOS 降采样）
BODY_H = 0.94           # 角色高度占帧高的比例（上下各留 3%）
ORTHO = (FH * BODY_H)   # 正交投影下 1.0 个模型单位 = 多少像素

# ---- 光 ----
L_KEY = np.array([-0.42, 0.62, 0.66]); L_KEY /= np.linalg.norm(L_KEY)
L_FILL = np.array([0.68, -0.30, 0.50]); L_FILL /= np.linalg.norm(L_FILL)
AMB = 0.300
D_KEY = 0.92
D_FILL = 0.20
SPEC_K = 0.34
SPEC_P = 34.0
RIM_K = 0.30
RIM_COLOR = np.array([0.80, 0.94, 1.00])

# ---- 调色板（原作实测，见文件头）----
PAL = {
    "hair":    np.array([0.075, 0.075, 0.075]),
    "hair_d":  np.array([0.045, 0.045, 0.045]),
    "skin":    np.array([0.976, 0.788, 0.600]),
    "skin_d":  np.array([0.851, 0.537, 0.282]),
    "robe":    np.array([0.137, 0.475, 0.624]),
    "robe_d":  np.array([0.035, 0.098, 0.180]),
    "trim":    np.array([0.110, 0.647, 0.882]),
    "inner":   np.array([0.655, 0.745, 0.761]),
    "hem":     np.array([0.816, 0.898, 0.929]),
    "sash":    np.array([0.498, 0.169, 0.114]),   # 红：只用在袖口
    "belt":    np.array([0.088, 0.200, 0.330]),   # 深蓝腰封（原作腰带不是红的）
    "boot":    np.array([0.220, 0.175, 0.125]),
    "eye":     np.array([0.098, 0.098, 0.180]),
    "eye_l":   np.array([0.500, 0.760, 0.960]),
    "white":   np.array([0.980, 0.990, 1.000]),
    "teeth":   np.array([0.900, 0.870, 0.860]),
}

# 材质：base 颜色 + 高光强度 + 高光指数 + 边缘光强度
MAT = {}
def _mat(name, color, spec=SPEC_K, shin=SPEC_P, rim=RIM_K, emis=0.0):
    MAT[name] = dict(c=np.asarray(color, dtype=np.float64), spec=spec, shin=shin,
                     rim=rim, emis=emis)


_mat("hair", PAL["hair"], spec=0.16, shin=22.0)
_mat("hair_d", PAL["hair_d"], spec=0.30, shin=50.0)
_mat("skin", PAL["skin"], spec=0.16, shin=24.0, emis=0.10)
_mat("skin_d", PAL["skin_d"], spec=0.10, shin=20.0, emis=0.06)
_mat("robe", PAL["robe"], spec=0.16, shin=20.0)
_mat("robe_d", PAL["robe_d"], spec=0.20, shin=24.0)
_mat("trim", PAL["trim"], spec=0.46, shin=44.0)
_mat("inner", PAL["inner"], spec=0.22, shin=26.0)
_mat("hem", PAL["hem"], spec=0.20, shin=22.0)
_mat("sash", PAL["sash"], spec=0.30, shin=30.0)
_mat("belt", PAL["belt"], spec=0.26, shin=26.0)
_mat("boot", PAL["boot"], spec=0.22, shin=26.0)
_mat("eye", PAL["eye"], spec=0.85, shin=110.0, rim=0.10)
_mat("eye_l", PAL["eye_l"], spec=0.70, shin=90.0, rim=0.10)
_mat("white", PAL["white"], spec=0.90, shin=120.0, rim=0.05)
_mat("teeth", PAL["teeth"], spec=0.30, shin=40.0)

# ---- 身体比例（单位：全身高 = 1.0，脚底 y = 0，头顶 y = 1）----
Y_TOP = 0.965           # 发顶
Y_CROWN = 0.930         # 颅顶（发带位置）
Y_HEAD_C = 0.755        # 头心
R_HEAD_X = 0.186
R_HEAD_Y = 0.205
R_HEAD_Z = 0.184
Y_CHIN = Y_HEAD_C - R_HEAD_Y * 0.92
Y_NECK = 0.556
Y_SHOULDER = 0.540
Y_WAIST = 0.395
Y_HEM = 0.228
Y_HIP = 0.320
Y_KNEE = 0.130
Y_ANKLE = 0.052
Y_SOLE = 0.0
HW_SHOULDER = 0.200
HW_WAIST = 0.176
HW_HEM = 0.246
LEG_X = 0.082
ARM_R0 = 0.056
ARM_R1 = 0.044


# =====================================================================
# 网格构造
# =====================================================================
def _ellipsoid(rx, ry, rz, seg=22, ring=14, cy=0.0, squash_bottom=1.0):
    """椭球。返回 (verts, faces)。squash_bottom<1 时把下半部压扁（做圆顶颅/靴头）。"""
    verts = []
    for i in range(ring + 1):
        v = i / ring
        phi = v * math.pi                      # 0 = 顶, pi = 底
        sy = math.cos(phi)
        sr = math.sin(phi)
        y = cy + ry * sy
        if sy < 0.0:
            y = cy + ry * sy * squash_bottom
        # 下巴收一点：下半部横向略收
        taper = 1.0 - 0.16 * max(0.0, -sy) ** 1.5
        for j in range(seg):
            u = j / seg
            th = u * 2.0 * math.pi
            verts.append((rx * sr * math.cos(th) * taper,
                          y,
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
    """沿折线扫出的管（锥形肢体）。pts: [(x,y,z)...] 至少 2 点。"""
    pts = np.asarray(pts, dtype=np.float64)
    radii = np.asarray(radii, dtype=np.float64)
    n = len(pts)
    # 每个点处的切向
    tans = np.zeros_like(pts)
    tans[0] = pts[1] - pts[0]
    tans[-1] = pts[-1] - pts[-2]
    for i in range(1, n - 1):
        tans[i] = pts[i + 1] - pts[i - 1]
    # 固定参考轴，构造环
    up = np.array([0.0, 1.0, 0.0])
    verts = []
    for i in range(n):
        t = tans[i]
        nt = np.linalg.norm(t)
        if nt < 1e-9:
            t = np.array([0.0, 1.0, 0.0])
            nt = 1.0
        t = t / nt
        ref = up if abs(float(np.dot(t, up))) < 0.94 else np.array([1.0, 0.0, 0.0])
        u = np.cross(t, ref); u /= max(1e-9, np.linalg.norm(u))
        w = np.cross(t, u)
        for j in range(seg):
            th = j / seg * 2.0 * math.pi
            verts.append(tuple(pts[i] + (u * math.cos(th) + w * math.sin(th)) * radii[i]))
    faces = []
    for i in range(n - 1):
        for j in range(seg):
            a = i * seg + j
            b = i * seg + (j + 1) % seg
            c = (i + 1) * seg + j
            d = (i + 1) * seg + (j + 1) % seg
            faces.append((a, c, b))
            faces.append((b, c, d))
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


def _frustum(y0, y1, hw0, hw1, hd0, hd1, seg=26, cap_top=True, cap_bot=False,
             cx=0.0, cy_off=0.0):
    """上下不等宽的椭圆台（躯干、裙）。y0>y1 时从下往上。"""
    verts = []
    for i, (y, hw, hd) in enumerate(((y0, hw0, hd0), (y1, hw1, hd1))):
        for j in range(seg):
            th = j / seg * 2.0 * math.pi
            verts.append((cx + hw * math.cos(th), y, hd * math.sin(th)))
    faces = []
    for j in range(seg):
        a = j
        b = (j + 1) % seg
        c = seg + j
        d = seg + (j + 1) % seg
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


def _ring_band(y, hw, hd, thick, height, seg=30):
    """腰封/袖口/发带：一圈略鼓出来的环。"""
    verts = []
    for k in range(2):
        yy = y + height * (0.5 - k)
        hwk = hw + thick * (1.0 if k == 0 else 0.6)
        hdk = hd + thick * (1.0 if k == 0 else 0.6)
        for j in range(seg):
            th = j / seg * 2.0 * math.pi
            verts.append((hwk * math.cos(th), yy, hdk * math.sin(th)))
    faces = []
    for j in range(seg):
        a = j; b = (j + 1) % seg; c = seg + j; d = seg + (j + 1) % seg
        faces.append((a, b, c)); faces.append((b, d, c))
    return np.array(verts, dtype=np.float64), np.array(faces, dtype=np.int32)


def _sub_verts(verts, faces, keep):
    """按面保留过滤（发型的「脸上开洞」用）。"""
    faces = faces[keep]
    return verts, faces


# =====================================================================
# 角色装配
# =====================================================================
def _soft(x, inner, band):
    """|x| <= inner 时为 1，|x| >= inner+band 时 0，中间 smoothstep 过渡。"""
    t = min(1.0, max(0.0, (abs(x) - inner) / max(1e-6, band)))
    return 1.0 - t * t * (3.0 - 2.0 * t)


def _hair_rr(a_deg, th_deg):
    """头发壳的半径倍率：脸窗口内压回头内部，其余地方包在外。

    这是整条头发造型的**唯一**控制面。用「位移」而不是「剪洞」：
    开洞会在洞的边缘留下开放曲面（屏幕上就是两片薄纸般的黑旗 + 阶梯状发际线，
    而且转身时洞跟着转，把脸侧切出一道直边）。位移式是闭合曲面，边界平滑。
    """
    aa = abs(a_deg)
    # 两个方位角常量，职责不同（混用一个会让侧视整颗头变成黑球）：
    #   phi_mask  —— 脸窗口在方位角上的半宽：要盖到耳后，侧面才有脸颊
    #   phi_shape —— 椭圆上/下界的归一化参考宽度：只决定正面发际线与下巴
    phi_mask = 104.0
    phi_w = 72.0
    # 脸窗口的上界（= 发际线）：两侧（太阳穴）低、中间高，正中再压一个小缺口当中分
    # 发际线基准必须够高，否则额头全被刘海盖住（只剩一个「黑头盔 + 小脸」）。
    th_top = (34.0
              - 27.0 * (min(aa, phi_w) / phi_w) ** 1.8
              - 6.0 * math.exp(-(a_deg / 7.0) ** 2))
    # 窗口下界必须**随方位角往上收**：对所有方位角都用同一个 th_bot，
    # 窗口就是球面上一条横贯的宽腰带 —— 正面看是脸，侧面看是半张脸
    # （读作「一张脸从头包到脚」）。改成椭圆：正中到下巴，侧面只到太阳穴。
    # 指数 2.6：只在接近太阳穴时才把下界抬高，否则可见皮肤会从中间向两侧
    # 收成一个尖 V（下巴变尖）。
    k = (min(aa, phi_w) / phi_w) ** 2.6
    th_bot = -76.0 + 58.0 * k
    mid = (th_top + th_bot) * 0.5
    half = (th_top - th_bot) * 0.5
    w = _soft(a_deg, phi_mask - 5.0, 6.0) * _soft(th_deg - mid, half - 5.0, 6.0)
    return 1.042 - 0.188 * w


def _hair_shell():
    """头发：闭合球面网格 + 脸区径向下沉（见 _hair_rr 的说明）。"""
    seg, rows = 148, 76
    verts = []
    for i in range(rows + 1):
        th = -90.0 + 180.0 * i / rows
        st, ct = math.sin(math.radians(th)), math.cos(math.radians(th))
        for j in range(seg):
            a = -180.0 + 360.0 * j / seg
            rr = _hair_rr(a, th)
            sa, ca = math.sin(math.radians(a)), math.cos(math.radians(a))
            verts.append((sa * ct * R_HEAD_X * rr,
                          Y_HEAD_C + st * R_HEAD_Y * rr,
                          ca * ct * R_HEAD_Z * rr))
    faces = []
    for i in range(rows):
        for j in range(seg):
            a = i * seg + j
            b = i * seg + (j + 1) % seg
            c = a + seg
            d = b + seg
            faces.append((a, b, c))
            faces.append((b, d, c))
    return np.array(verts, dtype=np.float64), np.array(faces, dtype=np.int32)


def _bun():
    """颅顶发髻 + 束发带。

    原作最显眼的识别点就是头顶那个束起来的髻，它必须**鼓出**发壳轮廓之外，
    否则 160px 下完全读不出来（贴在球面上的光带只是「一道浅色条纹」）。
    做法：一颗扁椭球坐在颅顶，略大于发壳半径；发带箍在它与发壳的交界处。
    """
    chunks = []
    # 向上收尖的髻：根部宽、梢部细。做成扁圆盘会读作贝雷帽/锅盖提手。
    rx = R_HEAD_X * 0.56
    bz = -R_HEAD_Z * 0.12
    by = Y_HEAD_C + R_HEAD_Y * 0.905
    v, f = _tube([(0.0, by - 0.046, bz), (0.0, by + 0.008, bz),
                  (0.0, by + 0.038, bz - 0.005), (0.0, by + 0.052, bz - 0.010)],
                 [rx * 0.92, rx, rx * 0.62, rx * 0.18], seg=18)
    chunks.append((v, f, "hair"))
    # 束发带：箍在髻根（浅青白）
    v, f = _ring_band(by - 0.026, rx * 1.06, rx * 1.06, 0.007, 0.024, seg=20)
    chunks.append((v, f, "hem"))
    # （两侧的「翘起发包」已删除：正视时正好在髻的左右各戳出一个尖，读作猫耳）
    return chunks


def _band_arc(th_deg, half_phi_deg, seg=12, r=0.0150):
    """浅青白发带：沿颅顶前半球的一条细带（做成管子，避免开放薄片的台阶边）。"""
    th = math.radians(th_deg)
    lim = math.radians(half_phi_deg)
    st, ct = math.sin(th), math.cos(th)
    rr = 1.062
    n = 30
    pts = []
    for i in range(n + 1):
        a = math.radians(-181.0) if False else (-lim + 2.0 * lim * i / n)
        sa, ca = math.sin(a), math.cos(a)
        pts.append((sa * ct * R_HEAD_X * rr,
                    Y_HEAD_C + st * R_HEAD_Y * rr,
                    ca * ct * R_HEAD_Z * rr))
    return _tube(pts, [r] * (n + 1), seg=seg, cap0=False, cap1=False)


def _side_locks():
    """两束从太阳穴垂到下颌的鬓发。

    没有它，脸的左右两侧就是「皮肤/头发」一条生硬的交界线；有了它，
    边界被头发盖住，读作「头发框着一张脸」。
    """
    chunks = []
    for s in (-1.0, 1.0):
        pts = []
        rad = []
        for k in range(5):
            u = k / 4.0
            a = math.radians(94.0 - 16.0 * u)          # 贴在耳前，不挡脸
            th = math.radians(12.0 - 56.0 * u)         # 从太阳穴垂到下颌
            rr = 1.030 - 0.012 * u
            st, ct = math.sin(th), math.cos(th)
            pts.append((math.sin(a) * ct * R_HEAD_X * rr * s,
                        Y_HEAD_C + st * R_HEAD_Y * rr,
                        math.cos(a) * ct * R_HEAD_Z * rr))
            rad.append(0.026 - 0.017 * u)
        v, f = _tube(pts, rad, seg=12, cap0=False, cap1=False)
        chunks.append((v, f, "hair"))
    return chunks


def _ponytail(swing=0.0):
    """高马尾：从颅顶后方甩出的锥形管。swing 是左右摆（弧度）。"""
    base = np.array([0.0, Y_HEAD_C + R_HEAD_Y * 0.760, -R_HEAD_Z * 0.760])
    # S 形侧摆：两个不同频率的正弦叠加，避免「一根笔直的棍」
    def sx(k, amp):
        return amp * (math.sin(swing * k) * 0.72 + math.sin(swing * k * 2.7) * 0.28)
    # 向后甩：只有轻微下沉和侧摆，长度约半个头宽（≈0.19），末端收尖。
    # 做成垂到腰的长条会让侧视变成一块拖着的黑布、背视变成一条竖线。
    p0 = base + np.array([0.0, -0.012, -0.052])
    p1 = base + np.array([sx(0.9, 0.010), -0.048, -0.092])
    p2 = base + np.array([sx(1.3, 0.020), -0.096, -0.112])
    p3 = base + np.array([sx(1.8, 0.026), -0.148, -0.116])
    p4 = base + np.array([sx(2.2, 0.028), -0.196, -0.108])
    v, f = _tube([base, p0, p1, p2, p3, p4],
                 [0.040, 0.052, 0.050, 0.040, 0.024, 0.007], seg=14)
    return v, f


def _ponytail_side(swing=0.0):
    """马尾旁束：稍短、稍细、偏一侧，让背视读作「一束头发」而不是一根绳。"""
    base = np.array([0.030, Y_HEAD_C + R_HEAD_Y * 0.700, -R_HEAD_Z * 0.760])
    q0 = base + np.array([0.006, -0.020, -0.046])
    q1 = base + np.array([0.010, -0.066, -0.082])
    q2 = base + np.array([0.012, -0.116, -0.096])
    q3 = base + np.array([0.010, -0.160, -0.090])
    return _tube([base, q0, q1, q2, q3],
                 [0.026, 0.032, 0.030, 0.022, 0.006], seg=10)


def _eyes(direction="down", side_sign=1.0):
    """眼睛：白眼球 + 大虹膜 + 瞳孔 + 两个高光 + 上眼睑。

    z 每次都按「脸部球面」算，眼睛才不会浮空或被脸吃掉。
    """
    out = []

    def z_at(x, y, push=1.0):
        yy = (y - Y_HEAD_C) / R_HEAD_Y
        rem = max(0.02, 1.0 - yy * yy - (x / R_HEAD_X) ** 2)
        return math.sqrt(rem) * R_HEAD_Z * push

    sides = {"down": (-1.0, 1.0), "left": (1.0,), "right": (-1.0,), "up": ()}[direction]
    for s in sides:
        ex = s * 0.066
        ey = Y_HEAD_C - R_HEAD_Y * 0.16
        ez = z_at(ex, ey) * 0.960
        v, f = _ellipsoid(0.040, 0.045, 0.012, seg=16, ring=12)
        out.append((v + np.array([ex, ey, ez - 0.012]), f, "white"))
        v, f = _ellipsoid(0.032, 0.037, 0.010, seg=16, ring=12)
        out.append((v + np.array([ex, ey - 0.004, ez - 0.004]), f, "eye_l"))
        v, f = _ellipsoid(0.017, 0.022, 0.009, seg=14, ring=10)
        out.append((v + np.array([ex, ey - 0.006, ez + 0.002]), f, "eye"))
        v, f = _ellipsoid(0.010, 0.012, 0.007, seg=10, ring=8)
        out.append((v + np.array([ex - s * 0.010, ey + 0.016, ez + 0.006]), f, "white"))
        v, f = _ellipsoid(0.005, 0.006, 0.004, seg=8, ring=6)
        out.append((v + np.array([ex + s * 0.014, ey - 0.014, ez + 0.005]), f, "white"))
        v, f = _ellipsoid(0.043, 0.012, 0.012, seg=14, ring=8)
        out.append((v + np.array([ex, ey + 0.040, ez - 0.006]), f, "hair"))
    return out


def _brows(direction="down"):
    out = []
    sides = {"down": (-1.0, 1.0), "left": (1.0,), "right": (-1.0,), "up": ()}[direction]
    for s in sides:
        ex = s * 0.074
        ey = Y_HEAD_C + R_HEAD_Y * 0.085
        yy = (ey - Y_HEAD_C) / R_HEAD_Y
        ez = math.sqrt(max(0.05, 1.0 - yy * yy - (ex / R_HEAD_X) ** 2)) * R_HEAD_Z
        v, f = _ellipsoid(0.026, 0.0060, 0.009, seg=12, ring=6)
        v = v + np.array([ex, ey, ez - 0.004])
        # 斜一点：外端略高
        v[:, 1] += s * v[:, 0] * 0.10
        out.append((v, f, "hair"))
    return out


def _mouth(direction="down"):
    out = []
    if direction != "down":
        return out          # 侧视/背视不画鼻嘴：红嘴会正好落在轮廓边缘，像贴了个红点
    yn = Y_HEAD_C - R_HEAD_Y * 0.30
    zn = math.sqrt(max(0.05, 1.0 - ((yn - Y_HEAD_C) / R_HEAD_Y) ** 2)) * R_HEAD_Z
    v, f = _ellipsoid(0.010, 0.007, 0.006, seg=10, ring=6)
    out.append((v + np.array([0.0, yn, zn + 0.002]), f, "skin_d"))
    ym = Y_HEAD_C - R_HEAD_Y * 0.62
    zm = math.sqrt(max(0.05, 1.0 - ((ym - Y_HEAD_C) / R_HEAD_Y) ** 2)) * R_HEAD_Z
    v, f = _ellipsoid(0.014, 0.005, 0.008, seg=12, ring=6)
    out.append((v + np.array([0.0, ym, zm - 0.002]), f, "sash"))
    return out


def _arm(s, swing):
    """s = -1 左 / +1 右。swing 是前后摆角（弧度，正 = 前摆）。"""
    # 肩点外移、肘腕继续外撇：手臂必须整条露在裙摆外侧。
    # 留在躯干里的话，160px 下只剩两只手浮在裙边上（读作米色蛋）。
    # 起点必须在躯干**内部**：放在躯干外面时，tube 的平封口（cap0 圆盘）
    # 会整个露在肩头正对主光，渲染成一块反光斜板（读作肩上搭了块钢板）。
    sh = np.array([s * (HW_SHOULDER * 0.78), Y_SHOULDER - 0.016, 0.0])
    L1, L2 = 0.150, 0.140
    elb = sh + np.array([s * 0.086, -L1 * math.cos(swing * 0.55), L1 * math.sin(swing * 0.55)])
    wri = elb + np.array([s * 0.030, -L2 * math.cos(swing), L2 * math.sin(swing)])
    chunks = []
    # 和服式宽袖：肩部窄、一路向下缓慢张开到袖口。
    # 关键约束：张开必须发生在**肩线以下**。之前肩点就以 0.92R 起、肘部炸到
    # 1.34R，第一段是从肩部直接张开的角，剪影上就是肩上两块折纸三角。
    v, f = _tube([sh, elb, wri],
                 [ARM_R0 * 0.74, ARM_R0 * 1.16, ARM_R1 * 1.34], seg=16)
    chunks.append((v, f, "robe"))
    # 袖口护腕（红）
    v2, f2 = _tube([wri + (elb - wri) * 0.02, wri + (wri - elb) * 0.26],
                   [ARM_R1 * 1.30, ARM_R1 * 1.12], seg=16)
    chunks.append((v2, f2, "sash"))
    # 手
    v3, f3 = _ellipsoid(0.036, 0.042, 0.034, seg=12, ring=10)
    hand_c = wri + (wri - elb) * 0.22
    v3 = v3 + np.array([hand_c[0], hand_c[1], hand_c[2]])
    chunks.append((v3, f3, "skin_d"))
    return chunks


def _leg(s, swing, lift):
    hip = np.array([s * LEG_X, Y_HIP, 0.0])
    knee = np.array([s * LEG_X * 0.94, Y_KNEE, math.sin(swing * 0.6) * 0.030 - lift * 0.010])
    ank = np.array([s * LEG_X * 0.90, Y_ANKLE + lift * 0.055,
                    math.sin(swing) * 0.055 - lift * 0.022])
    chunks = []
    # 裤腿用浅灰蓝：robe_d 太深，160px 下是两根黑影柱子；
    # 原作下摆以下是浅色（#A7BEC2/#D0E5ED）+ 深棕靴。
    v, f = _tube([hip, knee, ank], [0.062, 0.050, 0.041], seg=14)
    chunks.append((v, f, "inner"))
    # 靴
    toe = ank + np.array([0.0, -Y_ANKLE * 0.50, 0.062])
    v2, f2 = _tube([ank + np.array([0.0, 0.050, 0.0]), ank,
                    ank + np.array([0.0, -0.010, 0.040]), toe],
                   [0.046, 0.050, 0.047, 0.032], seg=14)
    chunks.append((v2, f2, "boot"))
    return chunks


# =====================================================================
# 光栅化
# =====================================================================
def _rotate_y(V, ang):
    c, s = math.cos(ang), math.sin(ang)
    R = np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])
    return V @ R.T


def _normals(V, F, mats, mat_names):
    """按材质分组累加面法线 → 顶点法线（同材质内部平滑，跨材质断开）。"""
    N = np.zeros_like(V)
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    lengths = np.linalg.norm(fn, axis=1)
    lengths[lengths < 1e-12] = 1.0
    fn = fn / lengths[:, None]
    # 判断每个面属于哪个材质段
    cum = np.cumsum([0] + [0])  # 占位
    seg_id = np.zeros(len(F), dtype=np.int32)
    start = 0
    for i, m in enumerate(mats):
        pass
    # 简化：用面中心的法线与顶点平均即可（同材质内部足够）
    for k in range(3):
        np.add.at(N, F[:, k], fn)
    ln = np.linalg.norm(N, axis=1)
    ln[ln < 1e-12] = 1.0
    return N / ln[:, None], fn


def _merge2(chunks):
    V = []
    F = []
    mats = []
    face_mat = []
    off = 0
    for idx, (v, f, m) in enumerate(chunks):
        V.append(v)
        F.append(f + off)
        mats.append(m)
        face_mat.append(np.full(len(f), idx, dtype=np.int32))
        off += len(v)
    return (np.concatenate(V, axis=0), np.concatenate(F, axis=0),
            mats, np.concatenate(face_mat))


def build2(pose):
    return _merge2(_build_chunks(pose))


def _build_chunks(pose):
    chunks = []
    _dir = pose.get("_dir", "down")
    chunks += _leg(-1.0, pose["leg_l"], pose["lift_l"])
    chunks += _leg(1.0, pose["leg_r"], pose["lift_r"])
    # 下半身分两段：腰→髋缓张（上衣下摆），髋→衣摆再张（裙）。
    # 一段从腰直接张到衣摆是个大圆锥 —— 160px 下读作帐篷/灯罩。
    v, f = _frustum(Y_WAIST + 0.012, Y_HIP + 0.014, HW_WAIST * 0.99, HW_WAIST * 1.20,
                    HW_WAIST * 0.92, HW_WAIST * 1.10, seg=30, cap_top=False)
    chunks.append((v, f, "robe"))
    # 裙摆下段在 Y_HEM+0.040 处切成两段（上段 robe / 下段 hem），
    # 两段半径按同一条母线插值，交界处严格共线 —— 这样下摆浅青带是裙摆
    # 自己的下缘，而不是套在里面的第二个圆锥（套一层会让两者在轮廓处互相
    # 穿透，屏幕上就是左右各戳出一截白舌，像端着个托盘）。
    # 裙摆两侧的深蓝暗条：原作的袍子侧面是 #113257，暗部占画面 12.1%
    # 而我只做到 4.7% —— 光靠光照压不出来（主光偏向正前方），
    # 所以补两块真正的深色几何贴在裙摆两翼。
    for _s in (-1.0, 1.0):
        vv, ff = _frustum(Y_HIP + 0.020, Y_HEM + 0.004, HW_WAIST * 0.46, HW_HEM * 0.40,
                          HW_WAIST * 1.02, HW_HEM * 0.94, seg=10, cap_top=False)
        vv = vv.copy()
        vv[:, 0] += _s * HW_WAIST * 0.98
        chunks.append((vv, ff, "robe_d"))
    v, f = _frustum(Y_HIP + 0.018, Y_HEM + 0.040, HW_WAIST * 1.20, 0.2410,
                     HW_WAIST * 1.10, 0.2350, seg=30, cap_top=False)
    chunks.append((v, f, "robe"))
    v, f = _frustum(Y_HEM + 0.040, Y_HEM, 0.2410, HW_HEM,
                    0.2350, HW_HEM * 0.98, seg=30, cap_top=False)
    chunks.append((v, f, "hem"))
    # （下摆浅青段已并入上面的裙摆分割，这里不再套第二层圆锥）
    v, f = _ring_band(Y_WAIST, HW_WAIST * 1.005, HW_WAIST * 0.80, 0.007, 0.038, seg=30)
    chunks.append((v, f, "belt"))
    v, f = _ring_band(Y_WAIST + 0.032, HW_WAIST * 0.92, HW_WAIST * 0.74, 0.004, 0.014, seg=30)
    chunks.append((v, f, "belt"))
    # 正面门襟：从领口到下摆的一条浅青内衬，原作青蓝袍正中就是这道浅色。
    v, f = _frustum(Y_SHOULDER - 0.010, Y_HEM + 0.030, HW_SHOULDER * 0.115, 0.010,
                    HW_SHOULDER * 0.085, 0.009, seg=8, cap_top=False)
    v = v.copy()
    v[:, 2] += HW_SHOULDER * 0.60
    chunks.append((v, f, "hem"))
    v, f = _frustum(Y_SHOULDER + 0.004, Y_WAIST, HW_SHOULDER, HW_WAIST * 1.01,
                    HW_SHOULDER * 0.72, HW_WAIST * 0.92, seg=30, cap_top=False)
    chunks.append((v, f, "robe"))
    # 交领：两条从肩窝斜向中间的窄带（不做成「贴在肩上的两块板」）
    for s in (-1.0, 1.0):
        v, f = _frustum(Y_SHOULDER - 0.004, Y_WAIST + 0.060,
                        HW_SHOULDER * 0.10, 0.010, HW_SHOULDER * 0.07, 0.009,
                        seg=8, cap_top=False)
        v = v.copy()
        v[:, 0] += s * HW_SHOULDER * 0.30
        chunks.append((v, f, "trim"))
    v, f = _frustum(Y_SHOULDER - 0.014, Y_WAIST + 0.050,
                    HW_SHOULDER * 0.26, 0.030, HW_SHOULDER * 0.17, 0.015,
                    seg=12, cap_top=False)
    chunks.append((v, f, "inner"))
    # 脖子：与脸同色（skin_d 太橙，露出来是一块橙色楔形），半径贴近头球底部，
    # 上端埋进头球里，只露最低的一小段。
    v, f = _tube([(0.0, Y_NECK + 0.030, 0.0), (0.0, Y_SHOULDER + 0.002, 0.0)],
                 [0.062, 0.070], seg=14, cap0=False)
    chunks.append((v, f, "skin"))
    chunks += _arm(-1.0, pose["arm_l"])
    chunks += _arm(1.0, pose["arm_r"])
    v, f = _ellipsoid(R_HEAD_X, R_HEAD_Y, R_HEAD_Z, seg=28, ring=18, cy=Y_HEAD_C)
    chunks.append((v, f, "skin"))
    v, f = _hair_shell()
    chunks.append((v, f, "hair"))
    # 浅青白发带：原作头顶最显眼的识别点，之前 `_band_arc()` 定义了却没调用，
    # 所以 light 占比一直只有 3%（原作 11.6%）。rr 必须略大于发壳的 1.042。
    v, f = _band_arc(48.0, 128.0)
    chunks.append((v, f, "hem"))
    # 刘海不再是单独的薄片：发际线由 _hair_rr 的脸窗口产生（见该函数说明）
    v, f = _ponytail(pose.get("tail", 0.0))
    chunks.append((v, f, "hair"))
    v, f = _ponytail_side(pose.get("tail", 0.0))
    chunks.append((v, f, "hair"))
    chunks += _side_locks()
    chunks += _bun()
    chunks += _eyes(_dir)
    chunks += _brows(_dir)
    chunks += _mouth(_dir)
    return chunks


def render_frame(pose, direction, ss=SS):
    Wd, Hd = FW * ss, FH * ss
    V, F, mats, face_mat = build2(dict(pose, _dir=direction))
    # left/right 的符号必须与原作一致：原作朝左时脸偏左（_diag_facing.py 实测
    # orig-left dx=-2.97）。之前写成 left=+90°/right=-90°，实测 model-left 脸偏右
    # （dx=+12.58）—— 方向是反的，四向里侧视占一半，必须修正。
    ang = {"down": 0.0, "left": -math.pi / 2, "right": math.pi / 2, "up": math.pi}[direction]
    V = _rotate_y(V, ang)
    V = V + np.array([0.0, pose.get("bob", 0.0), 0.0])

    scale = ORTHO * ss
    cx = Wd * 0.5
    base_y = Hd - (Hd - ORTHO * ss) * 0.5
    PX = cx + V[:, 0] * scale
    PY = base_y - V[:, 1] * scale
    PZ = V[:, 2]

    # 面法线（平直 + 顶点法线平滑）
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

    # 不做背面剔除：刘海/发壳是开放网格，一剔就整片消失；
    # 闭合物件的遮挡本来就由 z-buffer 负责。
    idx = np.arange(len(F))
    if len(idx) == 0:
        return Image.new("RGBA", (Wd, Hd), (0, 0, 0, 0))

    color = np.zeros((Hd, Wd, 3), dtype=np.float64)
    zbuf = np.full((Hd, Wd), -1e9, dtype=np.float64)
    abuf = np.zeros((Hd, Wd), dtype=np.float64)

    # 逐三角形光栅化
    for t in idx:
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
        sub_a = abuf[miny:maxy + 1, minx:maxx + 1]
        m = inside & (zz > sub_z)
        if not m.any():
            continue
        nx = w0 * vn[a, 0] + w1 * vn[b, 0] + w2 * vn[c, 0]
        ny = w0 * vn[a, 1] + w1 * vn[b, 1] + w2 * vn[c, 1]
        nz = w0 * vn[a, 2] + w1 * vn[b, 2] + w2 * vn[c, 2]
        nl = np.sqrt(nx * nx + ny * ny + nz * nz)
        nl[nl < 1e-9] = 1.0
        nx, ny, nz = nx / nl, ny / nl, nz / nl
        # 双面：法线永远朝相机（否则背面一片死黑）
        flip = nz < 0.0
        nx = np.where(flip, -nx, nx)
        ny = np.where(flip, -ny, ny)
        nz = np.where(flip, -nz, nz)

        mt = MAT[mats[face_mat[t]]]
        base = mt["c"]
        dk = np.clip(nx * L_KEY[0] + ny * L_KEY[1] + nz * L_KEY[2], 0.0, 1.0)
        df = np.clip(nx * L_FILL[0] + ny * L_FILL[1] + nz * L_FILL[2], 0.0, 1.0)
        # Blinn 高光
        hx, hy, hz = L_KEY[0], L_KEY[1], L_KEY[2] + 1.0
        hl = math.sqrt(hx * hx + hy * hy + hz * hz)
        hx, hy, hz = hx / hl, hy / hl, hz / hl
        sp = np.clip(nx * hx + ny * hy + nz * hz, 0.0, 1.0) ** mt["shin"] * mt["spec"]
        rim = (1.0 - np.clip(nz, 0.0, 1.0)) ** 3.0 * mt["rim"]

        lum = AMB + D_KEY * dk + D_FILL * df + mt["emis"]
        r = base[0] * lum + sp + rim * RIM_COLOR[0]
        g = base[1] * lum + sp + rim * RIM_COLOR[1]
        bl = base[2] * lum + sp + rim * RIM_COLOR[2]
        r = np.clip(r, 0.0, 1.0); g = np.clip(g, 0.0, 1.0); bl = np.clip(bl, 0.0, 1.0)

        sel = m
        sub_c = color[miny:maxy + 1, minx:maxx + 1]
        sub_c[sel, 0] = r[sel]
        sub_c[sel, 1] = g[sel]
        sub_c[sel, 2] = bl[sel]
        sub_z[sel] = zz[sel]
        sub_a[sel] = 1.0
        zbuf[miny:maxy + 1, minx:maxx + 1] = sub_z
        color[miny:maxy + 1, minx:maxx + 1] = sub_c
        abuf[miny:maxy + 1, minx:maxx + 1] = sub_a

    rgba = np.zeros((Hd, Wd, 4), dtype=np.uint8)
    rgba[:, :, :3] = (color * 255.0 + 0.5).astype(np.uint8)
    rgba[:, :, 3] = (abuf * 255.0 + 0.5).astype(np.uint8)
    big = Image.fromarray(rgba, "RGBA")
    return big.resize((FW, FH), Image.LANCZOS)


# =====================================================================
# 动作
# =====================================================================
# (arm_l, arm_r, leg_l, leg_r, lift_l, lift_r, bob, tail)
WALK_POSES = [
    (-0.34, 0.34, 0.42, -0.42, 0.00, 0.30, -0.006, 0.05),
    (-0.10, 0.10, 0.14, -0.14, 0.00, 0.10, 0.000, 0.00),
    (0.34, -0.34, -0.42, 0.42, 0.30, 0.00, -0.006, -0.05),
    (0.10, -0.10, -0.14, 0.14, 0.10, 0.00, 0.000, 0.00),
]
RUN_POSES = [
    (-0.62, 0.62, 0.72, -0.72, 0.00, 0.55, -0.012, 0.10),
    (-0.30, 0.30, 0.36, -0.36, 0.00, 0.30, 0.004, 0.03),
    (0.10, -0.10, -0.10, 0.10, 0.55, 0.00, 0.014, -0.04),
    (0.62, -0.62, -0.72, 0.72, 0.55, 0.00, -0.012, -0.10),
    (0.30, -0.30, -0.36, 0.36, 0.30, 0.00, 0.004, -0.03),
    (-0.10, 0.10, 0.10, -0.10, 0.00, 0.55, 0.014, 0.04),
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


def ref_frame(direction, idx=0):
    """原像素帧（黑底转 alpha），用于并排对照。"""
    sheet = Image.open(SRC_SHEET).convert("RGBA")
    row = {"left": 0, "right": 1, "down": 2, "up": 3}[direction]
    cell = sheet.crop((idx * 50, row * 50, idx * 50 + 50, row * 50 + 50))
    a = np.asarray(cell).astype(np.int16)
    # 四邻域 flood fill 从边框起剥掉黑底
    h, w = a.shape[:2]
    dark = (a[:, :, :3].max(axis=2) < 45)
    from collections import deque
    seen = np.zeros((h, w), bool)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if dark[y, x] and not seen[y, x]:
                seen[y, x] = True; q.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if dark[y, x] and not seen[y, x]:
                seen[y, x] = True; q.append((y, x))
    while q:
        y, x = q.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and dark[ny, nx] and not seen[ny, nx]:
                seen[ny, nx] = True; q.append((ny, nx))
    a[:, :, 3] = np.where(seen, 0, 255)
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")
    bb = out.split()[3].getbbox()
    if bb:
        out = out.crop(bb)
    return out


def preview():
    print("rendering ...", flush=True)
    pad = 10
    tiles = []
    for d in DIRS:
        mine = render_frame(pose_of(WALK_POSES[0]), d)
        ref = ref_frame(d)
        # 两者都缩到真实 160px 高
        def to160(im):
            k = 160.0 / im.size[1]
            return im.resize((max(1, int(round(im.size[0] * k))), 160), Image.LANCZOS)
        tiles.append((d, to160(mine), to160(ref)))
    cellw = max(max(t[1].size[0], t[2].size[0]) for t in tiles) + pad
    out = Image.new("RGB", (cellw * 4, 160 * 3 + 90), (250, 250, 252))
    dr = ImageDraw.Draw(out)
    f = _font(15)
    f2 = _font(13)
    for i, (d, mine, ref) in enumerate(tiles):
        x = i * cellw + pad // 2
        for j, (im, lab) in enumerate(((ref, "原像素 20x31"), (mine, "3D渲染"))):
            y = 26 + j * 55
            # 白底 + 5× 放大对齐
            w5 = im.resize((im.size[0] * 5, im.size[1] * 5), Image.NEAREST)
            x5 = x + (cellw - pad - w5.size[0]) // 2
            dr.text((x5, 6 + j * 0), "", font=f)
            out.paste(w5, (x5, 24 + j * 810 // 1 if False else 24), w5)
        dr.text((x + 4, 0), d, font=f)
    # 上面那版排版太挤：重做一张干净的对照图
    out = Image.new("RGB", (4 * 340, 2 * 900 + 40), (250, 250, 252))
    dr = ImageDraw.Draw(out)
    for i, (d, mine, ref) in enumerate(tiles):
        for j, (im, lab) in enumerate(((ref, "原像素"), (mine, "3D渲染"))):
            w5 = im.resize((im.size[0] * 5, im.size[1] * 5), Image.NEAREST)
            bx = i * 340 + (340 - w5.size[0]) // 2
            by = 26 + j * 900 + (880 - w5.size[1]) // 2
            out.paste(w5, (bx, by), w5)
            dr.text((i * 340 + 8, 6 + j * 900), "%s / %s" % (d, lab), font=f)
    p = os.path.join(APP, "_model_ab.png")
    out.save(p)
    print("saved", p, out.size)
    # 单帧预览（四向 @192x240 放大 3×）
    prev = Image.new("RGB", (FW * 4 * 3, FH * 3), (250, 250, 252))
    for i, d in enumerate(DIRS):
        im = render_frame(pose_of(WALK_POSES[0]), d)
        prev.paste(im.resize((FW * 3, FH * 3), Image.LANCZOS), (i * FW * 3, 0), 
                   im.resize((FW * 3, FH * 3), Image.LANCZOS))
    p2 = os.path.join(APP, "_model_4dir.png")
    prev.save(p2)
    print("saved", p2, prev.size)
    return p


def main(argv):
    if "--preview" in argv:
        preview()
        return
    print("building walk sheet ...", flush=True)
    s1 = build_sheet()
    s1.save(os.path.join(OUT_DIR, "player_shenqingya.png"))
    print("saved player_shenqingya.png", s1.size, flush=True)
    print("building run sheet ...", flush=True)
    s2 = build_run_sheet()
    s2.save(os.path.join(OUT_DIR, "player_shenqingya_run.png"))
    print("saved player_shenqingya_run.png", s2.size, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
