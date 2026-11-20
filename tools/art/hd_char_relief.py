# -*- coding: utf-8 -*-
# 【已停用 · 勿运行】这不是现役产线。现役是 `tools/art/hd_char_chibihead.py`
#   （立绘头 + 程序化 Q 版躯干，见 docs/DEVELOPMENT_LOG.md 第五之十二节）。
#   本文件保留仅供追溯：跑它会把 godot/assets/char/player_shenqingya*.png 覆盖成旧版。
"""p61：把「浮雕着色的立绘上身」接上程序化腿脚，产出四向精灵表。

## 与 hd_char_hd2 的根本差别
`hd_char_hd2` 是**重建**（三维几何 + 立绘当贴图）→ 输出里大量是"我画的形状"。
本脚本是**改造**：
1. 立绘按 `_delean` 扶正 → 上身**原样保留**（轮廓/衣褶/发丝/五官全是画师的）；
2. `_relief.relief()` 由 alpha 距离场 + 头部球面鼓包求法线打光 → 得到体积，
   但**不改变任何颜色分区**；
3. 下半身（立绘 y361 以下淡出、没有腿）程序化补一条深蓝内衬裙 + 靴；
4. 四向：正面原样；左右用网格形变做侧转（sin 位移，不旋转）；
5. 走/跑用 `_warp` 做呼吸 + 摆臂位移。

## 输出契约（与工程绑定，不可改）
`godot/assets/char/player_shenqingya.png` 768×960（4 列×4 行，单帧 192×240，行序 down/left/right/up）
`godot/assets/char/player_shenqingya_run.png` 1152×960（6 列×4 行，单帧 192×240）
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import _relief as RL

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT_DIR = os.path.join(ROOT, "godot", "assets", "char")

FW, FH = 192, 240
COLS, ROWS = 4, 4
RUN_COLS = 6
DIRS = ("down", "left", "right", "up")

SS = 3                      # 超采样
FOOT_Y = 232.0              # 脚底基线（帧坐标）
TOP_Y = 6.0                 # 发顶位置
P_TEX_BOT = 361.0           # 立绘实色下沿（衣摆口）

# ★ 下半身配色必须**照立绘实测**取，不能想当然：
#   立绘 y240..470 的实测是「白袍继续往下垂 + 底边一道浅蓝滚边 +
#   中间垂下一条深灰蓝飘带」，深蓝只是腰封。把袍摆画成深蓝 = 一块横贯画面的
#   暗色平板，就是「站在讲台后面」的观感来源。
C_ROBE = (0.855, 0.878, 0.912)      # 袍摆白（略低于上身，避免下半太亮抢眼）
C_ROBE_L = (0.960, 0.972, 0.985)
C_ROBE_D = (0.640, 0.680, 0.745)
C_TRIM = (0.620, 0.800, 0.890)      # 底边浅蓝滚边
C_STRAP = (0.330, 0.375, 0.455)     # 中间垂下的深灰蓝飘带
# ★ 裤色：与白袍同色时 160px 下读作「白色睡裤/连体衣」；
#   纯深蓝又读作现代牛仔裤。取中间——灰蓝，既同色系又能与袍面区分。
C_PANTS = (0.235, 0.275, 0.380)
C_PANTS_L = (0.335, 0.385, 0.500)
C_BOOT = (0.205, 0.180, 0.150)
C_BOOT_L = (0.330, 0.295, 0.250)
INK = (0.105, 0.095, 0.135)

_WALK = [(0.30, -0.30, 0.020), (-0.10, 0.20, -0.010), (0.34, -0.34, 0.024), (-0.12, 0.22, -0.006)]
_RUN = [(0.52, -0.50, 0.040), (0.10, 0.06, -0.020), (-0.30, 0.34, 0.026),
        (-0.52, 0.50, -0.010), (-0.08, -0.06, 0.020), (0.30, -0.34, 0.030)]

_cache = {}


def _portrait():
    """扶正后的立绘上身（RGBA），缓存在超采样分辨率。"""
    key = ("up", SS)
    if key in _cache:
        return _cache[key]
    src = Image.open(RL.P_TEX).convert("RGBA")
    up = RL.delean(src)
    up = up.crop((0, 0, up.size[0], int(P_TEX_BOT) + 2))
    # alpha 硬化：立绘下半截是淡出，直接保留会让裙子叠一层白雾
    a = np.array(up).astype(np.float64) / 255.0
    al = a[:, :, 3]
    al = np.clip((al - 0.12) / 0.80, 0.0, 1.0)
    a[:, :, 3] = al
    up = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8), "RGBA")
    r = RL.relief(up, relief_k=2.2)
    # ★ 下摆换形：立绘在 P_TEX_BOT 处是一条**水平硬切**（画师把半身像裁掉了），
    #   直接贴在裤腿上就是「袍子被横着剪断」。这里把最下 26px 的 alpha
    #   按浅弧削掉（中间长、两侧短），读作被风微微吹起的布料下缘。
    a = np.array(r).astype(np.float64) / 255.0
    al = a[:, :, 3]
    H, W = al.shape
    hem0 = H - 30
    xs = np.arange(W, dtype=np.float64)
    u = (xs - (W - 1) * 0.5) / max(1.0, (W - 1) * 0.5)
    cut = hem0 + 14.0 * (1.0 - np.clip(1.0 - u * u, 0.0, 1.0))     # 中间比两侧多留 14px
    rows = np.arange(H, dtype=np.float64)[:, None]
    fade = np.clip((cut[None, :] - rows) / 6.0, 0.0, 1.0)
    al = al * np.where(rows < hem0, 1.0, fade)
    a[:, :, 3] = np.clip(al, 0.0, 1.0)
    r = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8), "RGBA")
    _cache[key] = r
    return r


# 上身占「发顶→脚底」的比例。立绘是半身像，下半截交给程序化胯摆 + 腿 + 靴。
# 0.72 让下半身只占 28%（与 NPC 的腿占比同档）；0.64 时腿长达 36%，
# 160px 下读作「两根高跷」——先把上半身的权重给足，腿才不抢视线。
UPPER_FRAC = 0.72
# 上身宽度上限（占帧宽比例）。立绘左右各有甩出画外的长袖，不限制会超出画布。
UPPER_MAX_W = 0.86


def _scaled_upper():
    """立绘上身缩放到超采样画布上的目标高度（单位：帧坐标 × SS）。

    ★ 必须同时受高度与宽度约束：立绘是 400×363 的宽幅半身像（含向两侧甩出
    的长袖），只按高度缩放会让宽度超出 192 帧宽 → 手臂被画布边缘裁掉。

    ★ 还必须返回**内容中轴**：立绘扶正后身体中轴在 P_AXIS_X=138，
    而画布宽 400（几何中心 200）—— 按画布居中会把人物整体顶左 ~15%。
    逐行取 alpha 中位数得到真实中轴，交给调用方对齐帧中心。
    """
    up = _portrait()
    target = int(round((FOOT_Y - TOP_Y) * UPPER_FRAC * SS))
    k = target / float(up.size[1])
    w = int(round(up.size[0] * k))
    max_w = int(round(FW * UPPER_MAX_W * SS))
    if w > max_w:
        k = max_w / float(up.size[0])
        w = max_w
        target = max(1, int(round(up.size[1] * k)))
    out = up.resize((w, target), Image.LANCZOS)
    # 裁到内容包围盒：这样画布中心**就是**身体中心，
    # 后续 _skirt/_boots/_side_warp 全部按画布中心算，不会再各自偏移。
    bb = out.split()[3].point(lambda v: 255 if v > 40 else 0).getbbox()
    if bb:
        out = out.crop(bb)
    # ★ 裁完必须**再缩一次**到精确目标高度：上面裁掉的是立绘下摆的弧形余量
    #   （约占 28%），不补缩的话上身只剩目标的 3/4，腿被拉得比上身还长。
    th = max(1, int(round((FOOT_Y - TOP_Y) * UPPER_FRAC * SS)))
    if out.size[1] != th:
        tw = max(1, int(round(out.size[0] * th / float(out.size[1]))))
        out = out.resize((tw, th), Image.LANCZOS)
    return out, out.size[0] * 0.5


def _legs(w, h, leg_l=0.0, leg_r=0.0, bob=0.0):
    """下半身：白袍前摆（垂到底、带浅蓝滚边）+ 深灰蓝飘带 + 两条裤腿 + 靴。

    ⚠ `w`/`h` 都是**超采样画布尺寸**（已含 SS），函数内不再乘 SS。

    ★ 造型依据（立绘 y240..470 实测）：画师画的是「白袍继续往下垂，
    底边一道浅蓝滚边，正中垂下一条深灰蓝飘带，双手扶腰带」。
    所以下半身的主体是**白袍前摆**（宽、有 3 道纵向明暗），
    腿只在袍摆下缘露出一小截 —— 深蓝裤腿从两侧微露，靴子在最底。
    这也解决了「腿占太多」：袍摆盖到脚踝上方，腿只露 ~10%。
    """
    S = SS
    Wd, Hd = int(w), int(h)
    px = np.zeros((Hd, Wd, 4), np.float64)
    cx = Wd * 0.5
    robe = np.array(C_ROBE, np.float64)
    robe_l = np.array(C_ROBE_L, np.float64)
    robe_d = np.array(C_ROBE_D, np.float64)
    trim = np.array(C_TRIM, np.float64)
    strap = np.array(C_STRAP, np.float64)
    pants = np.array(C_PANTS, np.float64)
    pants_l = np.array(C_PANTS_L, np.float64)
    boot = np.array(C_BOOT, np.float64)
    boot_l = np.array(C_BOOT_L, np.float64)

    # ★ 下半身布料纹理：从立绘取一块**纯白袍面**（x84..120 / y200..286，
    #   实测评测该矩形内全是对角白袍，无腰带/手/胸甲纹）。程序化正弦褶皱
    #   只能给「哪里暗一点」，给不出画师的笔触与布纹走向。
    tex = None
    try:
        por = _portrait().convert(RGBA)
        patch = por.crop((84, 200, 120, 286))
        pa = np.asarray(patch).astype(np.float64) / 255.0
        pa[:, :, 3:4] = 1.0
        tex = pa[:, :, :3]
    except Exception:
        tex = None

    # ★ 袍摆长度：0.74 时袍子一路垂到脚背，160px 下下半身就是「一根白管子」。
    #   立绘的袍是**过膝**短袍，膝下露裤与靴 —— 露出腿脚才有人形。
    # ★ 袍摆必须**过膝以上**，露出整段小腿，否则 160px 下下半身是一根白锥，
    #   读作「长裙/漏斗」，完全看不出有腿。
    hem_y = int(round(Hd * 0.42))       # 袍摆下缘：膝上
    boot_top = int(round(Hd * 0.80))    # 靴子上沿
    # ★ 袍摆宽度必须**明显小于肩宽**，且向脚踝收拢。
    #   0.200/0.176 时袍摆几乎和肩一样宽 → 160px 下读作「两根白柱子/讲台」。
    #   立绘的袍子是重力收拢的，下摆只比两条裤腿合起来略宽。
    # ★ 上沿要**接住袖子下沿**（实测上身底部 429/457≈0.94·Wd），
    #   再沿重力快速收窄。0.185 时腰线处一个 148→56px 的陡缩 = 漏斗，
    #   0.450 时又成了花瓶。取 0.30 并让收窄指数控制节奏。
    hw_top = Wd * 0.185
    hw_hem = Wd * 0.120
    HEM_ARC = int(round(Hd * 0.045))    # 下缘浅弧：中间比两侧低

    # 1) 裤腿：袍下露出的一小截，用**浅色**（立绘的袍是白色的，露出的应是
    #   白袍里衬/浅色裤，不是深蓝牛仔裤）。深蓝裤会立刻读作「现代裤子」。
    # ★ 腿必须**随步态前后摆动**。此前 _legs 只按静态画，四帧的腿完全一样，
    #   走路全靠上半身 bob —— 160px 下就是「一块纸板在滑动」。
    #   摆法：两条腿交替前后错位（down/up 用横向错位表示前后），
    #   抬起的那条腿缩短一点、靴子上提，另一条踏实。
    for sgn in (-1.0, 1.0):
        swing = leg_l if sgn < 0 else leg_r
        lift = max(0.0, swing) * 0.115
        lcx = cx + sgn * Wd * 0.108 + swing * Wd * 0.075
        for y in range(0, int(boot_top - lift * Hd)):
            t = y / max(1.0, boot_top - 1.0)
            hw = Wd * (0.062 - 0.012 * t)
            xa = max(0, int(round(lcx - hw)))
            xb = min(Wd - 1, int(round(lcx + hw)))
            if xb <= xa:
                continue
            xs = np.arange(xa, xb + 1, dtype=np.float64)
            u = (xs - lcx) / max(1e-6, hw)
            cyl = np.clip(1.0 - 0.70 * u * u, 0.0, 1.0)
            lum = np.clip(0.35 + 0.65 * cyl, 0.0, 1.0)
            px[y, xa:xb + 1, :3] = pants[None, :] + (pants_l - pants)[None, :] * lum[:, None]
            px[y, xa:xb + 1, 3] = 1.0

    # 2) 白袍前摆：从腰垂到脚边，下缘带浅弧（中间低、两侧高）
    #   ★ 三条铁律（都是被目检打回来的）：
    #     ① 不能上窄下宽 —— 摆幅一过肩宽就读作「一口钟」/「讲台」；
    #     ② 不能上下等宽 —— 读作「一个白色方块」，没有垂坠感；
    #     ③ 下缘不能是直线 —— 直线底边让整块布像块板，加 35‰·Hd 的浅弧就活。
    _shadow_h = int(round(Hd * 0.13))   # 腰带在袍摆上的投影高度
    for y in range(0, hem_y + HEM_ARC):
        t = min(1.0, y / max(1.0, hem_y - 1.0))
        hw = hw_top + (hw_hem - hw_top) * (t ** 1.55)
        # 下缘弧：走到 hem_y 之后，靠外侧的列提前结束（越靠边越短）
        if y > hem_y:
            pass
        xa = max(0, int(round(cx - hw)))
        xb = min(Wd - 1, int(round(cx + hw)))
        if xb <= xa:
            continue
        xs = np.arange(xa, xb + 1, dtype=np.float64)
        u = (xs - cx) / max(1e-6, hw)
        # 正中开衩：只在下段、且往下逐渐张开
        _gap = 0.0
        if y > hem_y * 0.42:
            _tg = (y - hem_y * 0.42) / max(1.0, (hem_y + HEM_ARC - hem_y * 0.42))
            _gap = 0.006 + 0.020 * _tg
        # ★ 褶皱必须**高对比、硬过渡**才在 160px 下读得出来。
        #   之前用 0.30~1.00 的柔和正弦，缩到 160px 后整块布是同一个灰白 →
        #   一条白方块。真画师的衣褶是「几道明确的黑缝 + 之间的大块亮面」，
        #   所以这里用 sin 的**陡峭化**（三次幂投射）做明暗分带。
        fold = 0.5 + 0.5 * np.sin(u * np.pi * 2.6 + 0.4)
        fold = fold ** 2.4                       # 陡峭化：暗带窄而深，亮带宽而亮
        cyl = np.clip(1.0 - 0.55 * u * u, 0.0, 1.0)
        lum = np.clip(0.18 + 0.82 * fold * (0.30 + 0.70 * cyl), 0.0, 1.0)
        lum = lum * (1.0 - 0.20 * t)             # 下缘压暗
        base = robe_d[None, :] + (robe_l - robe_d)[None, :] * np.clip(lum * 1.15, 0, 1)[:, None]
        # ★ 叠一层**画师真实的白袍布料**（从立绘 x84..120 / y200..286 取，
        #   那段是纯白袍面、无腰带无手无胸甲纹）。程序化的正弦褶皱只能给出
        #   「哪里暗一点」，给不出画师的笔触与布纹走向；贴一层把下半身从
        #   「程序化色块」拉回「同一张画」。
        if tex is not None:
            tu = np.clip(((xs - (cx - hw)) / max(1e-6, 2.0 * hw)) * (tex.shape[1] - 1), 0, tex.shape[1] - 1)
            tv = np.clip((y / max(1.0, float(hem_y + HEM_ARC))) * (tex.shape[0] - 1), 0, tex.shape[0] - 1)
            patch = tex[tv.astype(np.int32)][:, tu.astype(np.int32)]
            blend = 0.72
            base = base * (1.0 - blend) + patch * blend
        # 正中开衩：跳过中间几列不画（下面先画的裤子自然透出来）
        # ★ 上沿要有一层**接触阴影**：袍摆顶边正贴着腰带下缘，
        #   没有阴影时那块白布顶边是一条硬直线、比腰带亮得多，
        #   读作「腰上挂了一个白盒子」。渐变让布从腰带下面「长出来」。
        if _shadow_h > 0:
            _sh = 1.0 - 0.55 * math.exp(-(y / float(_shadow_h)) * 2.2)
            base = base * _sh
        if _gap > 0.0:
            ins = np.abs(u) > _gap
            sel = px[y, xa:xb + 1]
            sel[ins, :3] = base[ins]
            sel[ins, 3] = 1.0
            px[y, xa:xb + 1] = sel
        else:
            px[y, xa:xb + 1, :3] = base
            px[y, xa:xb + 1, 3] = 1.0

    # ★ 袍摆正中开衩：真实的袍/裙前襟是**两片**，中间露出一道竖缝能看到裤。
    #   一整块实心圆锥不管怎么加明暗都读作「锥形实体」（塑料感来源）。
    #   做法：在袍摆下段挖掉中间一小条 alpha，裤子自然从缝里透出来。
    #   ⚠ 不能「画完再清 alpha」—— px 是同一个数组，清 alpha 会把底下先画的
    #     裤子一起挖穿。所以只在**画袍子时跳过**中间这几列。

    # 3) 正中的深灰蓝飘带（从腰带垂下，压在白袍上）
    #   ★ 宽度必须窄：0.030·Wd（全宽 6%）在 160px 下是一条贯通的深色竖带，
    #     读作「裙子上贴了一条胶带」。缩到 0.014·Wd 并降低对比，只当阴影缝。
    sw = Wd * 0.014
    sx0 = max(0, int(round(cx - sw)))
    sx1 = min(Wd - 1, int(round(cx + sw)))
    if sx1 > sx0:
        for y in range(int(Hd * 0.06), int(hem_y * 0.97)):
            t = y / max(1.0, hem_y)
            px[y, sx0:sx1 + 1, :3] = strap * (0.86 + 0.10 * math.sin(t * 6.0))
            px[y, sx0:sx1 + 1, 3] = 1.0

    # 4) 袍摆下缘的浅蓝滚边：跟着下缘浅弧走，不是一条水平直线
    for y in range(hem_y - int(round(Hd * 0.02)), hem_y + HEM_ARC):
        t = min(1.0, y / max(1.0, hem_y - 1.0))
        hw = hw_top + (hw_hem - hw_top) * (t ** 1.55)
        xa = max(0, int(round(cx - hw)))
        xb = min(Wd - 1, int(round(cx + hw)))
        if xb <= xa:
            continue
        xs = np.arange(xa, xb + 1, dtype=np.float64)
        u = (xs - cx) / max(1e-6, hw)
        bot = hem_y + HEM_ARC * np.clip(1.0 - u * u, 0.0, 1.0)
        keep = y <= bot
        if not keep.any():
            continue
        seg = px[y, xa:xb + 1]
        seg[keep, :3] = trim
        seg[keep, 3] = 1.0
        px[y, xa:xb + 1] = seg

    # 5) 靴（露在裤脚下）：跟着腿一起摆动/抬起
    for sgn in (-1.0, 1.0):
        swing = leg_l if sgn < 0 else leg_r
        lift = max(0.0, swing) * 0.115
        lcx = cx + sgn * Wd * 0.108 + swing * Wd * 0.075
        bw = Wd * 0.062
        for y in range(int(boot_top - lift * Hd), Hd):
            t = (y - boot_top) / max(1.0, Hd - boot_top - 1.0)
            hw = bw * (1.0 + 0.22 * t)                   # 鞋头略微外扩
            xa = max(0, int(round(lcx - hw)))
            xb = min(Wd - 1, int(round(lcx + hw)))
            if xb <= xa:
                continue
            xs = np.arange(xa, xb + 1, dtype=np.float64)
            u = (xs - lcx) / max(1e-6, hw)
            cyl = np.clip(1.0 - 0.58 * u * u, 0.0, 1.0)
            lum = np.clip(0.40 + 0.60 * cyl, 0.0, 1.0)
            px[y, xa:xb + 1, :3] = boot[None, :] + (boot_l - boot)[None, :] * lum[:, None]
            px[y, xa:xb + 1, 3] = 1.0

    al = px[:, :, 3]
    img = Image.fromarray((np.clip(px, 0, 1) * 255).astype(np.uint8), "RGBA")
    img = img.filter(ImageFilter.GaussianBlur(S * 0.42))
    px = np.array(img).astype(np.float64) / 255.0
    m = Image.fromarray(((al > 0.35) * 255).astype(np.uint8), "L")
    inner = np.asarray(m.filter(ImageFilter.MinFilter(S * 3))).astype(np.float64) > 128
    edge = (np.asarray(m).astype(np.float64) > 128) & ~inner
    px[edge, 0] = INK[0]; px[edge, 1] = INK[1]; px[edge, 2] = INK[2]; px[edge, 3] = 1.0
    return Image.fromarray((np.clip(px, 0, 1) * 255).astype(np.uint8), "RGBA")


def _boots(w, h):
    """两只靴子。⚠ 尺寸已是超采样画布尺寸，不再乘 SS（同 `_skirt`）。"""
    S = SS
    Wd, Hd = int(w), int(h)
    img = Image.new("RGBA", (Wd, Hd), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = Wd * 0.5
    bw = Wd * 0.13
    for sgn in (-1, 1):
        x0 = cx + sgn * Wd * 0.16 - bw * 0.5
        d.rounded_rectangle([x0, Hd * 0.18, x0 + bw, Hd * 0.92],
                            radius=bw * 0.30, fill=tuple(int(c * 255) for c in C_BOOT) + (255,))
        d.ellipse([x0 - bw * 0.12, Hd * 0.74, x0 + bw * 0.82, Hd * 0.96],
                  fill=tuple(int(c * 255) for c in C_BOOT_L) + (255,))
    a = np.array(img).astype(np.float64) / 255.0
    al = a[:, :, 3]
    m = Image.fromarray(((al > 0.35) * 255).astype(np.uint8), "L")
    inner = np.asarray(m.filter(ImageFilter.MinFilter(S * 3))).astype(np.float64) > 128
    edge = (np.asarray(m).astype(np.float64) > 128) & ~inner
    a[edge, 0] = INK[0]; a[edge, 1] = INK[1]; a[edge, 2] = INK[2]; a[edge, 3] = 1.0
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8), "RGBA")


def _side_warp(im, k):
    """侧转：横向按 sin 压缩，制造 3/4 侧视（不旋转）。

    ⚠ 被压掉的左右两列必须**透明**，不能把边缘列拉伸回填：
    回填会把立绘最外侧那一列（白袍袖口的浅灰横纹）拉成一整条横带，
    侧视身侧于是挂着一块「灰条纹板」。
    """
    if k <= 0.0:
        return im
    W, H = im.size
    src = np.array(im)
    out = np.zeros_like(src)                       # 全透明底
    for y in range(H):
        t = y / max(1.0, H - 1.0)
        # 尖端（头顶/下摆）少压，中段多压，形成圆柱感
        f = math.sin(min(1.0, max(0.0, t)) * math.pi) ** 0.4
        sh = int(round(W * 0.5 * k * f))
        if sh <= 0:
            out[y] = src[y]
            continue
        out[y, sh:W - sh] = src[y, sh:W - sh]
    return Image.fromarray(out, "RGBA")


def _back_head(im):
    """背视：把正面的脸换成后脑勺。

    ★ 必须做：立绘只有一个朝向。不处理的话 `up` 帧就是「正面」——
    玩家往前走时看到的是自己朝自己笑的脸，这比任何造型问题都刺眼。

    做法：逐行找到「脸的左右边界」，用该行**紧邻脸蛋两侧的真实发区颜色**
    横向插值填满中间。这样填出来的是画师自己的发色梯度（左侧偏暖、右侧偏冷），
    不会像我第一版那样填成一条纯黑横带（那版用肤色掩码，只盖住眼周、下巴露在外面）。
    """
    a = np.array(im).astype(np.float64) / 255.0
    rgb, al = a[:, :, :3], a[:, :, 3]
    H, W = al.shape
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    mx = np.maximum(np.maximum(r, g), b)
    skin = ((r - b) > 0.055) & (mx > 0.30) & ((g - b) > 0.02) & (al > 0.5)
    cnt = skin.sum(axis=1)
    face_rows = np.nonzero(cnt > max(6, int(W * 0.03)))[0]
    if len(face_rows) < 8:
        return im
    f_top, f_bot = int(face_rows[0]), int(face_rows[-1])
    # 发际线上方再往上盖 30%，让额头一整片都是头发（真人后脑没有发际线）
    top_fill = max(0, f_top - int((f_bot - f_top) * 0.30))
    for y in range(top_fill, min(H, f_bot + 2)):
        idx = np.nonzero(al[y] > 0.4)[0]
        if len(idx) < 8:
            continue
        xs0, xs1 = int(idx[0]), int(idx[-1])
        sk = np.nonzero(skin[y])[0]
        if len(sk) >= 4:
            l_end, r_beg = int(sk[0]), int(sk[-1])
        else:
            l_end = r_beg = (xs0 + xs1) // 2
        # 左右发源的参考色：脸蛋外侧 3~10px 的平均
        lref = rgb[y, max(xs0, l_end - 10):max(xs0 + 1, l_end - 2)]
        rref = rgb[y, min(xs1 - 1, r_beg + 2):min(xs1, r_beg + 11)]
        if len(lref) == 0 and len(rref) == 0:
            continue
        if len(lref) == 0:
            lref = rref
        if len(rref) == 0:
            rref = lref
        cl, cr = lref.mean(axis=0), rref.mean(axis=0)
        seg0, seg1 = max(0, l_end - 1), min(W - 1, r_beg + 1)
        if seg1 <= seg0:
            continue
        n = seg1 - seg0 + 1
        t = np.linspace(0.0, 1.0, n)[:, None]
        fill = cl[None, :] * (1.0 - t) + cr[None, :] * t
        # 后脑中央一道柔和暗部（体积感），不压死
        mid = 1.0 - np.abs(t[:, 0] - 0.5) * 2.0
        fill *= (1.0 - 0.16 * mid)[:, None]
        rgb[y, seg0:seg1 + 1, :] = fill
    a[:, :, :3] = rgb
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8), "RGBA")


def _hem_extend(up, extra_h, widen=0.02):
    """把立绘底部的袍摆继续往下延伸。

    ★ 为什么不补「腿」：立绘是半身像（画师只画到膝上就淡出了），腿的长短没有
      任何参考，前几版补出来的直筒深蓝柱子既不像腿也不像裤。中国古装长袍本来
      就垂到脚踝 —— 按「袍子垂地」处理是最忠于原画的。

    ★ 为什么必须「镜像复刻真实布料」而不是「取色再填」（v22~v26 五连败的总结）：
      立绘的袍摆上有画师的**同一条竖向褶皱**（明暗起伏、笔触边缘），任何
      「逐列取色 / 取平均色 / 取中位色」都会把那个起伏压平 —— 压平之后就是
      一块白板：v22 平均色=深灰板、v23 逐列=彩虹条、v24=棕片、
      v25=毛巾、v26=白板。**唯一能延续褶皱的做法是把画师那几行像素本身搬下来。**
      所以这里取衣摆口上方的一段真实像素，**纵向镜像**往下铺（镜像让接缝处
      的明暗连续，重复让褶皱周期自然），再乘纵向压暗与柱面明暗。

    返回 `(新图, 底边 y)`。
    """
    a = np.array(up).astype(np.float64) / 255.0
    rgb, al = a[:, :, :3], a[:, :, 3]
    H, W = al.shape

    # ★ 取色源带 = **白袍正面**（不含腰带、不含两侧深蓝长袖）。
    #   立绘是半身像，最底部那 46 行是腰带 + 银扣 + 双手 —— v27 直接搬它，
    #   延伸段就变成「一串腰带和手」，荒唐。真正可用的布料在腰以上的白袍区域。
    y0 = int(round(H * 0.56))
    y1 = int(round(H * 0.72))
    band = a[y0:y1]
    if band.shape[0] < 6:
        return up, H
    band_al, band_c = band[:, :, 3], band[:, :, :3]
    lum_b = band_c.sum(axis=2)

    # 身体中轴与「白袍本体」半宽：在源带里找每行中央的连续白亮段
    solid = (band_al > 0.55) & (lum_b > 1.90)
    cols = solid.sum(axis=0)
    idx_all = np.nonzero(cols > 0)[0]
    if not len(idx_all):
        return up, H
    cx = 0.5 * (int(idx_all.min()) + int(idx_all.max()))
    # 中央白段的半宽（取源带里最宽的那一行的中央连续段）
    hw_cen = 0.0
    for r in range(solid.shape[0]):
        idx = np.nonzero(solid[r])[0]
        if not len(idx):
            continue
        # 只保留跨过中轴的那一段
        near = idx[np.abs(idx - cx) < W * 0.5]
        if not len(near):
            continue
        run = [near[0]]
        segs = []
        for v in near[1:]:
            if v - run[-1] <= 3:
                run.append(v)
            else:
                segs.append(run)
                run = [v]
        segs.append(run)
        for s in segs:
            if s[0] - 4 <= cx <= s[-1] + 4:
                hw_cen = max(hw_cen, 0.5 * (s[-1] - s[0]))
    if hw_cen < W * 0.06:
        hw_cen = W * 0.16
    # 袍摆目标半宽：比白袍本体略宽（袍子往下是微微张开的）
    hw0 = hw_cen * 1.10

    Hd = H + int(extra_h)
    out = np.zeros((Hd, W, 4), np.float64)
    out[:H] = a
    nb = band.shape[0]
    xs = np.arange(W, dtype=np.float64)
    for k in range(int(extra_h)):
        t = (k + 1.0) / max(1.0, extra_h)
        y = H + k
        # 纵向镜像取源行：k=0 取源带底行（与接缝衔接），往回走到顶再折返。
        # 镜像而非重复，是为了让每个折返点的明暗连续、不留一条硬棱。
        j = k % (2 * nb - 2)
        sj = (nb - 1 - j) if j < nb else (j - (nb - 1))
        src = band[sj]
        hw = hw0 * (1.0 + widen * t)
        u = (xs - cx) / max(1e-6, hw)
        # 横向：把源带中央那段白袍按比例铺到目标宽度（画师的竖向褶皱因此保留）
        sx = np.clip(np.round(cx + u * hw_cen), 0, W - 1).astype(np.int64)
        cyl = np.clip(1.0 - 0.40 * u * u, 0.0, 1.0)
        shade = (1.0 - 0.18 * t) * (0.80 + 0.20 * cyl)
        col = src[sx, :3] * shade[:, None]
        keep = (np.abs(u) <= 1.0) & (src[sx, 3] > 0.5)
        out[y, keep, :3] = np.clip(col[keep], 0.0, 1.0)
        out[y, keep, 3] = 1.0
    # 底边浅弧：两侧比中间短
    u = (xs - cx) / max(1.0, hw0)
    cut = Hd - (extra_h * 0.10) * np.clip(1.0 - u * u, 0.0, 1.0)
    rowsy = np.arange(Hd, dtype=np.float64)[:, None]
    fade = np.clip((cut[None, :] - rowsy) / 3.0, 0.0, 1.0)
    out[:, :, 3] *= np.where(rowsy >= H, fade, 1.0)
    return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8), "RGBA"), Hd


def draw_char(direction, frame, anim="walk"):
    S = SS
    Wd, Hd = FW * S, FH * S
    img = Image.new("RGBA", (Wd, Hd), (0, 0, 0, 0))

    poses = _WALK if anim == "walk" else _RUN
    arm_l, arm_r, bob = poses[frame % len(poses)]
    # ★ 腿与手臂**反相**：左臂向前时左腿在后（真人步态）。
    leg_l = -arm_l
    leg_r = -arm_r

    up, uaxis = _scaled_upper()
    uw, uh = up.size
    ux = int(round(Wd * 0.5 - uaxis))
    uy = int(round((TOP_Y + bob * 4.0) * S))
    hem_y = uy + uh
    foot_px = int(round(FOOT_Y * S))          # 帧坐标 0 在顶部，直接乘 SS

    body = up
    if direction in ("left", "right"):
        body = _side_warp(body, 0.30)
    if direction == "up":
        body = _back_head(body)

    # ★ 上身底边必须**按曲率收口**，不能只做整条横向 alpha 渐隐。
    #   渐隐只让底边变糊，剪影仍是「一刀切平」—— 两侧袖口和中央袍摆同高，
    #   于是露出一条横贯 148px 的下沿，读作「站在讲台/柜台后面」。
    #   真衣服的下摆是**中间最低、两侧向上抬**（袖子先结束，袍身继续垂）。
    #   所以给每一列一个不同的截止高度：越靠外抬得越高。
    _arr = np.array(body)
    _al = _arr[:, :, 3].astype(np.float64) / 255.0
    _h, _w = _al.shape
    _cx = _w * 0.5
    _hem = _h - 1
    _xs = np.arange(_w, dtype=np.float64)
    _u = np.clip(np.abs(_xs - _cx) / max(1.0, _cx), 0.0, 1.0)
    _lift = (_u ** 1.5) * (_h * 0.16)          # 两侧最多上抬 16% 身高
    _band = max(2.0, _h * 0.055)               # 每列的柔化带宽
    _cut = (_hem - _lift)[None, :]
    _ys = np.arange(_h, dtype=np.float64)[:, None]
    _fade = np.clip((_cut - _ys) / _band, 0.0, 1.0)
    _al = _al * _fade
    _arr[:, :, 3] = np.clip(_al * 255.0, 0, 255).astype(np.uint8)
    body = Image.fromarray(_arr, "RGBA")

    bw = body.size[0]
    bx = int(round(Wd * 0.5 - bw * 0.5))

    # 下半身：程序化袍摆 + 露一小截靴（**不再延伸立绘**）
    #   ★ 为什么放弃「延伸立绘」（v22~v28 七连败的总结）：立绘是半身像，
    #     它最底部那几行是**腰带 + 银扣 + 双手**，任意窗口取样都会把这些
    #     元素复制下去 —— 平均色成深灰板、逐列取色成彩虹条、镜像铺设成
    #     「一串腰带」。画师的布料像素里根本不存在「膝盖以下的袍摆」，
    #     所以下半身必须自己画，不能指望从立绘里捞。
    low_top = hem_y - int(round(10 * S))
    low_h = int(round(foot_px - low_top))
    if low_h > 8:
        lg = _legs(bw, low_h, leg_l=leg_l, leg_r=leg_r, bob=bob)
        img.alpha_composite(lg, (bx, low_top))

    if direction == "right":
        body = body.transpose(Image.FLIP_LEFT_RIGHT)
    # 描边放在最后（先合成本体才能描出整体轮廓）
    body = RL.outline(body, px=2)
    img.alpha_composite(body, (bx, uy))

    return img.resize((FW, FH), Image.LANCZOS)


def build_sheet():
    sheet = Image.new("RGBA", (FW * COLS, FH * ROWS), (0, 0, 0, 0))
    for r, d in enumerate(DIRS):
        for c in range(COLS):
            sheet.alpha_composite(draw_char(d, c, "walk"), (c * FW, r * FH))
    return sheet


def build_run_sheet():
    sheet = Image.new("RGBA", (FW * RUN_COLS, FH * ROWS), (0, 0, 0, 0))
    for r, d in enumerate(DIRS):
        for c in range(RUN_COLS):
            sheet.alpha_composite(draw_char(d, c, "run"), (c * FW, r * FH))
    return sheet


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    s = build_sheet()
    p1 = os.path.join(OUT_DIR, "player_shenqingya.png")
    s.save(p1)
    print("saved", p1, s.size)
    s2 = build_run_sheet()
    p2 = os.path.join(OUT_DIR, "player_shenqingya_run.png")
    s2.save(p2)
    print("saved", p2, s2.size)
    bb = s.crop((0, 0, FW, FH)).getbbox()
    print("down frame bbox=", bb)


if __name__ == "__main__":
    main()
