# 【已停用 · 勿运行】这不是现役产线。现役是 `tools/art/hd_char_chibihead.py`
#   （立绘头 + 程序化 Q 版躯干，见 docs/DEVELOPMENT_LOG.md 第五之十二节）。
#   本文件保留仅供追溯：跑它会把 godot/assets/char/player_shenqingya*.png 覆盖成旧版。
"""【已废弃 · 勿运行】纯矢量重画主角 —— 迭代 23 版仍不达标，保留仅供追溯。

⚠️ **现役产线是 `hd_char_chibihead.py`**（立绘上半身 + 程序化腿脚，用户拍板的方案）。
本文件的 `main()` 会把 `godot/assets/char/player_shenqingya*.png` 覆盖成不合格的旧版，
**不要直接运行它**。留着是因为它完整记录了「纯矢量路线为什么走不通」——头大如黑头盔、
袖子从肩鼓出、侧脸糊成一整块淡黄椭圆。

--- 以下为原始文档 ---

主角「沈青崖」高清 2D 建模渲染器 —— 单帧 192x240（行走表 768x960 / 跑动表 1152x960）。

=== 为什么要重做（用户 m01923 的诉求）===
用户：「搞错了这个会话是做【逸剑风云决】2D复刻的……回到对逸剑风云决主角人物2D建模那里，
已经有高清图片，现在要高清人物进行2D建模」。

手上有两样真值：
    1. `godot/assets/char/player_shenqingya.png`（旧 512x640 / 单帧 128x160）
       = 原游戏像素精灵放大（`rebuild_chars.py` + `hd2d_octopath` 的 C 方案）。
       **设计真值**：高马尾 + 银发带、蓝白交领劲装、深蓝腰带、宽袖、下摆、背后剑。
       但观感仍是像素画 —— 每个源像素被画成 4~5px 硬色块。
    2. `godot/assets/portrait/shenqingya.png`（400x500，水彩半身立绘，
       源 `out_tex/portraits/900x835/T_Hero_WuDang_HeadImage1.png`）
       **材质/配色真值**：黑发（冷调高光）、暖白肤色、白袍 + 青色饰边、深蓝披肩与腰带。

历史教训（`rebuild_chars.py` / `hd2d_portrait.py` / `hd2d_octopath.py` 头注释）：
    - `hdq_upscale`(BICUBIC)  → 用户「你这只是放大」
    - `hd2d`(EPX)             → 用户「人物还是不符合 HD 2D 的设计」
    - `hdq_char3`(手绘 Q 版)  → 用户「完全不一样」
    - `hd2d_octopath`         → **用户拍板 C 方案**（像素网格保留 + 扩档 + 青色轮廓光）
→ 「放大」和「换设计」都不行。`hd2d_octopath` 的观感用户认，但它绑定在「保留源像素网格」上，
  所以渲染到多大画布都还是像素画。

本模块 = **真正的 2D 建模**：
    1. 造型用**矢量部件**重建（椭圆 / 圆角矩形 / 多边形 / 折线），不是放大像素块
       —— 放大到 192x240 仍是干净曲线，没有 4~5px 方块感；
    2. 比例 / 层级 / 装备部位照抄原像素精灵（设计不变）；
    3. 基色与材质梯度取自立绘（配色不改），青色饰边照抄源像素的 #1CA5E1 高光；
    4. 上色用 `hdq_shade.paint_part`（体积场 + 右上主光 + cel 量化 + 轮廓光 + AO），
       再叠 `Frame.silhouette` 的**同色系暗边**（`hdq.py` 铁律：不用粗黑描边）；
    5. 输出分辨率与源像素网格**无关** —— 这就是「高清建模」。

=== 尺寸契约（`godot/scripts/core/chibi_sprite.gd` 自动推导）===
    - 行走表 768x960（4 列 x 4 行）；跑动表 1152x960（6 列 x 4 行）；单帧 192x240
    - **两表帧高必须一致**（`godot/tests/verify_player_sheet.gd` 有一致性断言）
    - 行序固定 down / left / right / up
    - left 与 right 各自独立绘制（不是镜像）：源表左右行虽同源，但侧视高马尾
      往后甩的方向必须跟着朝向变，镜像会得到「头发往前飘」。

=== 画布留白 ===
旧表角色内容上下各留 4px；本模块把内容限制在 y 8..232（脚底基线 222 + 帧底 18px 余量），
**帧底不烘焙地面阴影** —— 阴影由运行时 `player.gd:_make_shadow()` 负责
（可随地形/抬脚变化，且不会与运行时阴影叠成两层）。

用法：
    python tools/art/hd_char_hd.py              # 出两张表
    python tools/art/hd_char_hd.py --only=walk  # 只出行走表
    python tools/art/hd_char_hd.py --preview    # 额外输出各方向单帧 3 倍大图
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import hdq_shade as H  # noqa: E402
from hdq_shade import Frame, hex2rgb, mix, shade_of  # noqa: E402

ROOT = HERE.parents[1]
OUT_CHAR = ROOT / "godot" / "assets" / "char"

# ── 契约常量 ────────────────────────────────────────────────────────────
FW, FH = 192, 240
COLS, ROWS = 4, 4
RUN_COLS = 6
SS = 3
DIRS = ("down", "left", "right", "up")

# ── 配色（逐点采样自 400x500 立绘；青色饰边取自源像素 #1CA5E1）──────────
PAL = {
    "hair":     "#211F27",
    "hair_d":   "#12111A",
    "hair_l":   "#4A5068",
    # 肤色：立绘 #E5C2A5 偏暗，精灵 #F9C999 偏亮；取中间调
    "skin":     "#F6D2AE",
    "skin_d":   "#DCA980",
    "skin_l":   "#FDE7CC",
    # 白袍
    "white":    "#F2F5F8",
    "white_d":  "#C6D0DA",
    "white_l":  "#FDFEFF",
    # 青蓝饰边（源像素 #1CA5E1 / #23799F）
    "cyan":     "#39B0DF",
    "cyan_d":   "#2277A0",
    "blue":     "#4E86B8",
    "blue_d":   "#356389",
    # 主袍：**白色**（立绘 `portrait/shenqingya.png` 的头部特写实拍：
    # 白袍 + 青蓝滚边 + 脖子上一条大大的深蓝围巾）。之前把深蓝当成主袍色
    # 是错的 —— 源像素里那块深蓝其实是围巾。
    "robe":     "#DCE5EE",
    "robe_d":   "#AEBDCC",
    "robe_l":   "#F1F6FA",
    "navy":     "#2E6096",
    "navy_d":   "#1B3E64",
    # 围巾（立绘里最醒目的一块冷蓝，压在肩颈上、垂到胸前）
    "scarf":    "#3170A6",
    "scarf_d":  "#1F4B76",
    "scarf_l":  "#5C9CC8",
    # 宽袖：白袍的袖子，只在暗部带一点冷灰蓝
    "sleeve":   "#DDE6EE",
    "sleeve_l": "#F4F8FB",
    # 腰带（源像素腰部是一道浅色横带）
    "sash":     "#22496F",
    "sash_d":   "#132C46",
    # 裤 / 靴
    "pants":    "#2A3A58",
    "boot":     "#2E3342",
    "boot_l":   "#4E566B",
    # 下摆红内衬（源像素 #D98948 / #995028）
    "red":      "#C05E3C",
    "red_d":    "#8A3C26",
    # 银发带 / 金属
    "silver":   "#CED0D9",
    "silver_l": "#F4F5F8",
    # 眼
    "eye":      "#2E5E84",
    "eye_l":    "#6FA8CC",
    "ink":      "#241F28",
}


def C(k):
    return hex2rgb(PAL[k])


# ── 比例（192x240 画布；脚底基线 222，帧底留 18px）────────────────────
#
# 源像素小人比例（紧裁 22x33，逐行宽度实测）：
#   y15..25 头（w 4→14）   = 全高 33%  ← **约 3 头身，比想象中矮胖**
#   y26..27 颈（w 10）     = 全高 6%
#   y28..37 躯干（w 12→18）= 全高 30%
#   y38..39 最宽（w 22）   = 垂下的宽袖袖口
#   y40..47 腿+靴（w 16→2）= 全高 24%，**腿是可见的**
# 由此反推：总宽/总高 ≈ 0.667，头宽/身宽 ≈ 0.64。【第一版画成 0.43 的瘦长条，
# 对比源图一眼就歪 —— 必须按这套比例，别凭感觉。】
CX = FW * 0.5
FOOT_Y = 230.0
HEAD_R = 41.0
HEAD_CY = 68.0
SHOULDER_Y = 96.0
WAIST_Y = 140.0
HEM_Y = 176.0
SHOULDER_HW = 54.0
WAIST_HW = 44.0
HEM_HW = 62.0


# ── 步态表（照搬 hdq_char3 的显式姿态表；两个坑都别再踩）────────────────
#
# 坑 1：腿只做水平位移（±1.3px）→ 4 帧看着一模一样。
# 坑 2：sin(phase) 驱动 → phase 0/90/180/270 的 sin 是 0/1/0/-1
#       → **第 0 帧与第 2 帧完全相同**（实测帧差 0.00）。
#
# 每项 = (左腿前后, 右腿前后, 左腿抬起, 右腿抬起, 重心下沉)
_WALK_POSES = [
    (+1.00, -1.00, 0.00, 0.00, 0.30),   # 左脚触地
    (+0.25, -0.25, 0.00, 1.00, 1.00),   # 右腿抬起过身
    (-1.00, +1.00, 0.00, 0.00, 0.30),   # 右脚触地
    (-0.25, +0.25, 1.00, 0.00, 1.00),   # 左腿抬起过身
]

_RUN_POSES = [
    (+1.00, -1.00, 0.00, 0.00, 0.15),   # 左脚触地
    (+0.55, -0.55, 0.00, 0.85, 0.85),   # 蹬地，右腿摆起
    (-0.15, +0.15, 0.00, 1.00, 1.30),   # 腾空
    (-1.00, +1.00, 0.00, 0.00, 0.15),   # 右脚触地
    (-0.55, +0.55, 0.85, 0.00, 0.85),   # 蹬地，左腿摆起
    (+0.15, -0.15, 1.00, 0.00, 1.30),   # 腾空
]


def _pose(anim, frame):
    if anim == "run":
        table = _RUN_POSES
        stride, lift, bob_amp = 15.0, 12.0, 3.6
        arm_amp, arm_bend = 9.0, 1.0
    else:
        table = _WALK_POSES
        stride, lift, bob_amp = 12.0, 8.0, 2.4
        arm_amp, arm_bend = 6.5, 0.0
    a_fwd, b_fwd, a_up, b_up, sink = table[frame % len(table)]
    return dict(
        leg_a=a_fwd * stride,
        leg_b=b_fwd * stride,
        lift_a=a_up * lift,
        lift_b=b_up * lift,
        bob=-sink * bob_amp,
        arm_amp=arm_amp,
        arm_bend=arm_bend,
    )


# ── 主渲染 ──────────────────────────────────────────────────────────────
def draw_char(direction, frame, anim="walk"):
    """渲染单帧 192x240 RGBA。"""
    f = Frame(FW, FH, SS)
    side = direction in ("left", "right")
    up = direction == "up"
    flip = -1.0 if direction == "left" else 1.0

    ps = _pose(anim, frame)
    leg_a, leg_b = ps["leg_a"], ps["leg_b"]
    lift_a, lift_b = ps["lift_a"], ps["lift_b"]
    bob = ps["bob"]
    arm_amp, arm_bend = ps["arm_amp"], ps["arm_bend"]
    # 手臂与同侧腿反向摆
    swing = -1.0 if leg_a > 1e-6 else (1.0 if leg_a < -1e-6 else 0.0)

    head_cy = HEAD_CY + bob
    shoulder_y = SHOULDER_Y + bob
    waist_y = WAIST_Y + bob
    hem_y = HEM_Y + bob * 0.6
    sh_hw = SHOULDER_HW * (0.74 if side else 1.0)
    wa_hw = WAIST_HW * (0.76 if side else 1.0)
    hem_hw = HEM_HW * (0.80 if side else 1.0)

    # 1. 脑后长发（在身体之后，侧面是一大片垂到背的黑发）
    _back_hair(f, side, up, flip, head_cy)

    # 2. 背后剑（细，斜挎；只在正面露一截柄，绝不穿出画布）
    _sword(f, side, up, bob)

    # 3. 后手
    if not side:
        _arm(f, -1, shoulder_y, waist_y, swing * arm_amp * 0.55, arm_bend, back=True, side=False)
        _arm(f, +1, shoulder_y, waist_y, -swing * arm_amp * 0.55, arm_bend, back=True, side=False)

    # 4. 腿 + 靴
    _legs(f, side, leg_a, leg_b, lift_a, lift_b, waist_y)

    # 5. 下摆（白袍 + 红内衬 + 青饰边）
    _robe_skirt(f, side, up, waist_y, hem_y, wa_hw, hem_hw)

    # 6. 脖子（画在躯干之前：躯干会把脖子下缘盖住，头会把上缘盖住，
    #    这样只露出一小段，不会像第一版那样拖出一根长木棍）
    #    背面看不到脖子（被后背长发盖住），所以 up 视图不画。
    if not up:
        f.part([("rr", dict(xy=(CX - 7.5, head_cy + HEAD_R * 0.62,
                                CX + 7.5, shoulder_y + 12), r=5.0))],
               C("skin_d"), depth_r=10.0, contrast=0.22)

    # 7. 躯干（白袍 + 交领 + 青饰边）
    _torso(f, side, up, shoulder_y, waist_y, sh_hw, wa_hw)

    # 8. 腰带（深蓝 + 银扣）
    _sash(f, side, waist_y, wa_hw)

    # 9. 前手（宽袖 + 青袖口 + 手）
    if side:
        near = -flip   # 侧视只露近侧那只手
        _arm(f, 1 if near > 0 else -1, shoulder_y, waist_y,
             swing * near * arm_amp, arm_bend, back=False, side=True)
    else:
        _arm(f, -1, shoulder_y, waist_y, -swing * arm_amp * 0.90, arm_bend, back=False, side=False)
        _arm(f, +1, shoulder_y, waist_y, swing * arm_amp * 0.90, arm_bend, back=False, side=False)

    # 10. 头
    _head(f, side, up, flip, head_cy)

    # 11. 剪影外轮廓：源像素是 `#181818` 的硬黑描边，`docs/DESIGN.md` 也要求
    #     「Q版、粗描边」。这里必须用真黑 + 足够粗，否则整体会像贴纸而不像角色。
    f.silhouette(hex2rgb("#141118"), 2.6, 0.92)

    return f.image()


# ── 躯干 ────────────────────────────────────────────────────────────────
def _torso(f, side, up, shoulder_y, waist_y, sh_hw, wa_hw):
    """上身：**白袍 + 青色滚边 + 脖子上一条大深蓝围巾**。
    真值来自立绘 `godot/assets/portrait/shenqingya.png` 的头部特写。
    ⚠️ 别把深蓝当主袍色 —— 源像素里那块深蓝其实是围巾（早期判断错过一次）。
    """
    # 主袍（白）：肩线带斜度、腰侧内收，避免画成一块梯形板
    f.part([("poly", dict(pts=[
        (CX - sh_hw * 0.72, shoulder_y - 5),
        (CX - sh_hw * 0.96, shoulder_y + 1),
        (CX + sh_hw * 0.96, shoulder_y + 1),
        (CX + sh_hw * 0.72, shoulder_y - 5),
        (CX + sh_hw * 0.98, shoulder_y + 17),
        (CX + wa_hw * 0.99, waist_y + 4),
        (CX - wa_hw * 0.99, waist_y + 4),
        (CX - sh_hw * 0.98, shoulder_y + 17),
    ]))], C("robe"), depth_r=34.0, contrast=0.54, cel=5)
    # 两侧暗面（把白袍从纸片变成柱体）
    for sgn in (-1, 1):
        f.blend([("poly", dict(pts=[
            (CX + sgn * sh_hw * 0.90, shoulder_y + 4),
            (CX + sgn * sh_hw * 0.98, shoulder_y + 18),
            (CX + sgn * wa_hw * 0.99, waist_y + 3),
            (CX + sgn * wa_hw * 0.82, waist_y + 3),
        ]))], C("robe_d"), alpha=0.55, depth_r=10.0, contrast=0.20)

    if up:
        f.part([("line", dict(pts=[(CX, shoulder_y + 8), (CX, waist_y - 3)], width=1.7))],
               C("robe_d"), depth_r=1.6, contrast=0.16)
        f.part([("rr", dict(xy=(CX - sh_hw * 0.80, shoulder_y - 2,
                                CX + sh_hw * 0.80, shoulder_y + 13), r=5.0))],
               C("scarf"), depth_r=16.0, contrast=0.46)
        f.part([("line", dict(pts=[(CX - sh_hw * 0.74, shoulder_y + 12),
                                   (CX + sh_hw * 0.74, shoulder_y + 12)], width=2.0))],
               C("scarf_l"), depth_r=1.8, contrast=0.30)
        return

    if side:
        f.part([("line", dict(pts=[
            (CX + 2.0, shoulder_y - 2),
            (CX + sh_hw * 0.52, shoulder_y + 4),
            (CX + wa_hw * 0.42, waist_y - 3),
        ], width=2.5))], C("cyan"), depth_r=1.9, contrast=0.32)
        f.part([("poly", dict(pts=[
            (CX - sh_hw * 0.30, shoulder_y - 2),
            (CX + sh_hw * 0.46, shoulder_y - 2),
            (CX + sh_hw * 0.40, shoulder_y + 26),
            (CX - sh_hw * 0.24, shoulder_y + 20),
        ]))], C("scarf"), depth_r=18.0, contrast=0.46)
        f.part([("line", dict(pts=[
            (CX - sh_hw * 0.20, shoulder_y + 4),
            (CX + sh_hw * 0.40, shoulder_y + 2),
        ], width=2.0))], C("scarf_l"), depth_r=1.8, contrast=0.28)
        return

    # 正面：交领两条青边
    for sgn in (-1, 1):
        f.part([("line", dict(pts=[
            (CX + sgn * sh_hw * 0.56, shoulder_y + 1),
            (CX + sgn * 5.0, shoulder_y + 20),
            (CX + sgn * 2.0, waist_y - 8),
        ], width=3.0))], C("cyan"), depth_r=2.2, contrast=0.34)
    f.part([("poly", dict(pts=[
        (CX - 6.0, shoulder_y + 3),
        (CX + 6.0, shoulder_y + 3),
        (CX + 1.0, shoulder_y + 24),
        (CX - 1.0, shoulder_y + 24),
    ]))], C("navy_d"), depth_r=7.0, contrast=0.30)
    # 大围巾：绕颈一圈 + 两片垂在胸前
    f.part([("rr", dict(xy=(CX - sh_hw * 0.52, shoulder_y - 6,
                            CX + sh_hw * 0.52, shoulder_y + 8), r=6.5))],
           C("scarf"), depth_r=15.0, contrast=0.50)
    # 胸前只垂一小段（不做成大三角胸兜）
    f.part([("poly", dict(pts=[
        (CX - sh_hw * 0.20, shoulder_y + 4),
        (CX + sh_hw * 0.16, shoulder_y + 2),
        (CX + sh_hw * 0.13, shoulder_y + 20),
        (CX - sh_hw * 0.17, shoulder_y + 21),
    ]))], C("scarf_d"), depth_r=10.0, contrast=0.42)
    f.part([("line", dict(pts=[
        (CX - sh_hw * 0.46, shoulder_y - 3),
        (CX, shoulder_y - 5),
        (CX + sh_hw * 0.46, shoulder_y - 3),
    ], width=2.2))], C("scarf_l"), depth_r=1.8, contrast=0.28)
def _sash(f, side, waist_y, wa_hw):
    """腰带：**深蓝宽带 + 青压边 + 银扣**（立绘腰部是深色束带，压在白袍上）。"""
    hw = wa_hw * (0.86 if side else 0.96)
    f.part([("rr", dict(xy=(CX - hw, waist_y - 4, CX + hw, waist_y + 14), r=3.4))],
           C("sash"), depth_r=12.0, contrast=0.40)
    f.part([("line", dict(pts=[(CX - hw, waist_y - 2), (CX + hw, waist_y - 2)], width=2.0))],
           C("cyan"), depth_r=1.8, contrast=0.30)
    f.part([("line", dict(pts=[(CX - hw, waist_y + 12), (CX + hw, waist_y + 12)], width=2.0))],
           C("cyan"), depth_r=1.8, contrast=0.30)
    if side:
        f.part([("rr", dict(xy=(CX + 1.5, waist_y + 1, CX + 12.0, waist_y + 10), r=2.4))],
               C("silver"), depth_r=7.0, contrast=0.54)
        return
    f.part([("rr", dict(xy=(CX - 7.5, waist_y + 1, CX + 7.5, waist_y + 11), r=3.0))],
           C("silver"), depth_r=8.0, contrast=0.58)
    f.part([("ell", dict(xy=(CX - 3.2, waist_y + 3.6, CX + 3.2, waist_y + 8.6)))],
           C("cyan"), depth_r=3.6, contrast=0.48)


def _robe_skirt(f, side, up, waist_y, hem_y, wa_hw, hem_hw):
    """下裳：**白袍下摆 + 青滚边 + 红色内衬**（与上身的白袍连贯）。
    止于 hem_y（脚上约 50px），腿与靴始终可见 —— 这是源像素精灵的显著特征。"""
    top = waist_y + 6
    f.part([("poly", dict(pts=[
        (CX - wa_hw * 1.04, top),
        (CX + wa_hw * 1.04, top),
        (CX + hem_hw * 1.00, hem_y - 5),
        (CX + hem_hw * 0.86, hem_y + 3),
        (CX, hem_y + 7),
        (CX - hem_hw * 0.86, hem_y + 3),
        (CX - hem_hw * 1.00, hem_y - 5),
    ]))], C("robe"), depth_r=38.0, contrast=0.50, cel=5)

    # 中央前片（略亮一档，制造层次；不是另一块白色，避免整片糊成白墙）
    f.part([("poly", dict(pts=[
        (CX - wa_hw * 0.34, top + 2),
        (CX + wa_hw * 0.34, top + 2),
        (CX + hem_hw * 0.40, hem_y - 2),
        (CX + hem_hw * 0.26, hem_y + 5),
        (CX - hem_hw * 0.26, hem_y + 5),
        (CX - hem_hw * 0.40, hem_y - 2),
    ]))], C("robe_l"), depth_r=18.0, contrast=0.26)

    if not up:
        # 红内衬：前襟中线露出一条（源像素下摆的橙红色内衬）
        f.part([("poly", dict(pts=[
            (CX - 3.0, hem_y - 14),
            (CX + 3.0, hem_y - 14),
            (CX + 2.4, hem_y + 5),
            (CX - 2.4, hem_y + 5),
        ]))], C("red"), depth_r=7.0, contrast=0.42)
    else:
        f.part([("line", dict(pts=[
            (CX - hem_hw * 0.90, hem_y - 6),
            (CX - hem_hw * 0.38, hem_y + 2),
            (CX, hem_y + 5),
            (CX + hem_hw * 0.38, hem_y + 2),
            (CX + hem_hw * 0.90, hem_y - 6),
        ], width=2.3))], C("cyan"), depth_r=2.1, contrast=0.28)

    # 下缘青色滚边（正面 / 侧面）
    if not up:
        f.part([("line", dict(pts=[
            (CX - hem_hw * 0.97, hem_y - 6),
            (CX - hem_hw * 0.50, hem_y + 3),
            (CX, hem_y + 7),
            (CX + hem_hw * 0.50, hem_y + 3),
            (CX + hem_hw * 0.97, hem_y - 6),
        ], width=2.1))], C("cyan"), depth_r=1.9, contrast=0.26)

    # 侧褶（让下摆不是一块死板）
    for k in (-0.76, 0.76):
        f.part([("line", dict(pts=[
            (CX + k * wa_hw * 1.0, top + 3),
            (CX + k * hem_hw * 1.0, hem_y - 3),
        ], width=1.4))], C("robe_d"), depth_r=1.4, contrast=0.16)


def _legs(f, side, leg_a, leg_b, lift_a, lift_b, waist_y):
    """腿 + 靴。正/背视靠「横向位移 + 长度差」表达迈步，侧视靠前后位移。"""
    leg_w = 14.0
    leg_gap = 9.5
    leg_top = waist_y + 28
    for sgn, dx_amt, lift in ((-1, leg_a, lift_a), (1, leg_b, lift_b)):
        if side:
            dx = dx_amt * 1.05
            base = CX + sgn * leg_w * 0.16
        else:
            norm = dx_amt / 12.0
            dx = norm * leg_w * 0.32
            base = CX + sgn * (leg_gap + leg_w * 0.5) * (1.0 + norm * 0.50)
        dy = -lift
        lx = base + dx
        # 裤
        f.part([("rr", dict(xy=(lx - leg_w * 0.50, leg_top + dy * 0.35,
                                lx + leg_w * 0.50, FOOT_Y - 13 + dy), r=leg_w * 0.42))],
               C("pants"), depth_r=leg_w * 0.92, contrast=0.42)
        f.part([("rr", dict(xy=(lx - leg_w * 0.48, leg_top + dy * 0.35,
                                lx + leg_w * 0.48, leg_top + 9 + dy * 0.35), r=leg_w * 0.38))],
               mix(C("pants"), C("white_d"), 0.18), depth_r=leg_w * 0.44, contrast=0.26)
        # 靴
        f.part([("rr", dict(xy=(lx - leg_w * 0.60, FOOT_Y - 16 + dy,
                                lx + leg_w * 0.60, FOOT_Y + dy), r=4.5))],
               C("boot"), depth_r=6.5, contrast=0.50)
        f.part([("rr", dict(xy=(lx - leg_w * 0.58, FOOT_Y - 16 + dy,
                                lx + leg_w * 0.58, FOOT_Y - 12.5 + dy), r=1.7))],
               C("boot_l"), depth_r=2.4, contrast=0.34)


def _arm(f, sgn, shoulder_y, waist_y, sw, bend=0.0, back=False, side=False):
    """宽袖 + 手：上臂短、袖口外扩下垂，分「肩头 — 袖身 — 袖口 — 手」四段。"""
    hw = 11.0
    ax = CX + sgn * (SHOULDER_HW * (0.70 if side else 0.86) + hw * 0.10)
    ay = shoulder_y + 6
    ah = (waist_y + 8) - ay

    sleeve = C("sleeve")
    if back:
        sleeve = mix(C("sleeve"), C("robe_d"), 0.55)

    fx = ax + sw * 0.60 + sgn * 1.5
    # 肩头（圆，把手臂和躯干连起来，避免「两个白棒子插在腰上」）
    f.part([("ell", dict(xy=(ax - hw * 1.05, ay - 9.0,
                             ax + hw * 1.05, ay + hw * 1.25)))],
           sleeve, depth_r=hw * 1.2, contrast=0.46)
    # 袖身：上窄下阔
    f.part([("poly", dict(pts=[
        (ax - hw * 0.50, ay + 1),
        (ax + hw * 0.50, ay + 1),
        (fx + hw * 0.82, ay + ah * 0.84),
        (fx - hw * 0.82, ay + ah * 0.84),
    ]))], sleeve, depth_r=hw * 1.5, contrast=0.46, cel=5)
    # 袖子内侧暗面
    f.part([("poly", dict(pts=[
        (ax + sgn * hw * 0.10, ay + 4),
        (ax + sgn * hw * 0.50, ay + 4),
        (fx + sgn * hw * 0.82, ay + ah * 0.82),
        (fx + sgn * hw * 0.34, ay + ah * 0.82),
    ]))], C("robe_d"), depth_r=hw * 1.1, contrast=0.30)
    # 袖口青色压边
    f.part([("rr", dict(xy=(fx - hw * 0.86, ay + ah * 0.76,
                            fx + hw * 0.86, ay + ah * 0.86), r=1.8))],
           C("cyan"), depth_r=2.4, contrast=0.36)
    # 袖口内衬
    f.part([("rr", dict(xy=(fx - hw * 0.60, ay + ah * 0.86,
                            fx + hw * 0.60, ay + ah * 0.93), r=2.0))],
           C("robe_d"), depth_r=2.6, contrast=0.34)
    # 手
    f.part([("ell", dict(xy=(fx - 6.0, ay + ah * 0.92,
                             fx + 6.0, ay + ah * 0.92 + 12.0)))],
           C("skin"), depth_r=5.6, contrast=0.46)
def _head(f, side, up, flip, head_cy):
    """头部（真值 = 立绘 `godot/assets/portrait/shenqingya.png` 的脸部特写）。

    立绘的头部**不是**圆脸大眼 Q 版，而是：
      · 中分长发，两大绺鬓发从太阳穴垂到胸前
      · 头顶高马尾 + 银箍（马尾往斜上甩）
      · 细长上挑眼 + 粗剑眉
      · 窄长脸，下巴收尖

    侧视的层序（踩过的坑）：颅底 → 后侧发帘（在脸之后）→ 脸 → 五官 →
    前侧刘海（只盖额头，绝不压到眼睛以下）。
    """
    r = HEAD_R
    hrx = r * (0.82 if side else 1.0)
    hcx = CX + (flip * r * 0.10 if side else 0.0)
    hair = C("hair")
    back = -flip

    # ① 颅底（背视图的颅底在 `_back_hair` 里画 —— 那一层在身体之后，
    #    否则层 ⑩ 的颅底会盖住围巾与衣领，背影像戴了个黑头盔）
    if not up:
        f.part([("ell", dict(xy=(hcx - hrx * 0.86, head_cy - r * 1.14,
                                 hcx + hrx * 0.86, head_cy + r * 0.34)))],
               hair, depth_r=r * 0.62, contrast=0.54, cel=4)
        f.blend([("ell", dict(xy=(hcx - hrx * 0.46, head_cy - r * 1.08,
                                  hcx + hrx * 0.72, head_cy - r * 0.54)))],
                C("hair_l"), alpha=0.26, depth_r=r * 0.22, contrast=0.14)

    if up:
        _ponytail_top(f, up=True, flip=flip, head_cy=head_cy, side=False)
        _hair_band(f, head_cy)
        return

    # ② 侧视：先画后侧那绺长发（在脸之后，形成「脸被头发包住」的层次）
    if side:
        f.part([("poly", dict(pts=[
            (hcx - hrx * 0.06, head_cy - r * 1.06),
            (hcx + back * hrx * 0.92, head_cy - r * 0.82),
            (hcx + back * hrx * 1.06, head_cy + r * 0.10),
            (hcx + back * hrx * 0.94, head_cy + r * 1.02),
            (hcx + back * hrx * 0.52, head_cy + r * 1.10),
            (hcx + back * hrx * 0.44, head_cy + r * 0.10),
        ]))], hair, depth_r=r * 0.34, contrast=0.50)

    # ③ 脸：上部椭圆（颧骨）+ 下部收尖（下颌）
    fx = CX + (flip * r * 0.40 if side else 0.0)
    jaw = r * (0.42 if side else 0.58)
    face_rx = r * (0.52 if side else 0.80)
    f.part([
        ("ell", dict(xy=(fx - face_rx, head_cy - r * 0.48,
                          fx + face_rx, head_cy + r * 0.52))),
        ("poly", dict(pts=[
            (fx - jaw, head_cy + r * 0.34),
            (fx + jaw, head_cy + r * 0.34),
            (fx + r * 0.30, head_cy + r * 0.92),
            (fx - r * 0.30, head_cy + r * 0.92),
        ])),
    ], C("skin"), depth_r=r * 0.46, contrast=0.14, cel=7)

    if side:
        # 侧脸：鼻梁高光 + 鼻尖小凸起
        f.blend([("line", dict(pts=[(fx + flip * r * 0.54, head_cy - r * 0.22),
                                   (fx + flip * r * 0.62, head_cy + r * 0.30)],
                              width=r * 0.06))], C("skin_l"),
                alpha=0.36, depth_r=r * 0.05, contrast=0.0, cel=1)
        f.blend([("line", dict(pts=[
            (fx + flip * r * 0.60, head_cy + r * 0.12),
            (fx + flip * r * 0.66, head_cy + r * 0.24),
        ], width=r * 0.035))], C("skin_d"), alpha=0.5,
                depth_r=r * 0.03, contrast=0.0, cel=1)
        # 耳朵（侧视才有）
        f.part([("ell", dict(xy=(hcx + back * r * 0.10 - r * 0.16,
                                  head_cy + r * 0.06,
                                  hcx + back * r * 0.10 + r * 0.16,
                                  head_cy + r * 0.42)))],
               C("skin"), depth_r=r * 0.16, contrast=0.34, cel=3)

    # ④ 五官
    _face(f, side, flip, head_cy, fx if side else None)

    # ⑤ 刘海（正/背视：中分两片；侧视：一片压额头的短帘）
    _bangs(f, side, flip, head_cy, hrx)

    # ⑥ 鬓发 + 银箍 + 马尾
    _side_locks(f, side, flip, head_cy, r, hrx)
    _hair_band(f, head_cy)
    _ponytail_top(f, up=False, flip=flip, head_cy=head_cy, side=side)


def _side_locks(f, side, flip, head_cy, r, hrx):
    """两绺垂到胸前的长鬓发 —— 立绘最醒目的轮廓特征（盖在肩与围巾之上）。"""
    hair = C("hair")
    for sgn in (-1, 1):
        if side and sgn * flip < 0:
            continue
        # 外缘：从太阳穴向外再向下，垂到 head_cy + 2.05r（胸前）
        f.part([("poly", dict(pts=[
            (CX + sgn * hrx * 0.70, head_cy - r * 0.50),
            (CX + sgn * hrx * 0.90, head_cy - r * 0.10),
            (CX + sgn * hrx * 0.86, head_cy + r * 0.58),
            (CX + sgn * hrx * 0.74, head_cy + r * 1.14),
            (CX + sgn * hrx * 0.60, head_cy + r * 1.24),
            (CX + sgn * hrx * 0.56, head_cy + r * 0.86),
            (CX + sgn * hrx * 0.52, head_cy + r * 0.20),
        ]))], hair, depth_r=r * 0.22, contrast=0.48)
        # 发丝一缕亮边
        f.blend([("line", dict(pts=[
            (CX + sgn * hrx * 0.74, head_cy - r * 0.04),
            (CX + sgn * hrx * 0.82, head_cy + r * 0.66),
            (CX + sgn * hrx * 0.68, head_cy + r * 1.10),
        ], width=1.6))], C("hair_l"), alpha=0.30, depth_r=r * 0.08,
            contrast=0.0, cel=1)
def _bangs(f, side, flip, head_cy, hrx):
    """刘海：正面是**中分两片**（中央露额头）；侧视是一片贴额头的短帘，
    下缘严格停在眉毛之上（否则侧脸会被头发糊住，这是踩过的坑）。"""
    r = HEAD_R
    top = head_cy - r * 0.92

    if side:
        s = flip
        f.part([("poly", dict(pts=[
            (CX - s * hrx * 0.34, top + r * 0.02),
            (CX + s * hrx * 0.32, top - r * 0.04),
            (CX + s * hrx * 0.86, top + r * 0.22),
            (CX + s * hrx * 0.94, top + r * 0.44),
            (CX + s * hrx * 0.66, top + r * 0.40),
            (CX + s * hrx * 0.26, top + r * 0.24),
            (CX - s * hrx * 0.26, top + r * 0.22),
        ]))], C("hair"), depth_r=r * 0.18, contrast=0.46)
        return

    for sgn in (-1, 1):
        f.part([("poly", dict(pts=[
            (CX + sgn * r * 0.03, top - r * 0.08),
            (CX + sgn * hrx * 0.30, top + r * 0.02),
            (CX + sgn * hrx * 0.72, top + r * 0.30),
            (CX + sgn * hrx * 0.98, top + r * 0.74),
            (CX + sgn * hrx * 1.02, top + r * 0.98),
            (CX + sgn * hrx * 0.90, top + r * 0.86),
            (CX + sgn * hrx * 0.78, top + r * 0.52),
            (CX + sgn * hrx * 0.38, top + r * 0.26),
            (CX + sgn * r * 0.06, top + r * 0.18),
        ]))], C("hair"), depth_r=r * 0.20, contrast=0.48)
    f.blend([("line", dict(pts=[(CX, top - r * 0.04), (CX, top + r * 0.24)],
                          width=1.2))], C("hair_d"), alpha=0.55,
            depth_r=1.2, contrast=0.10, cel=1)
def _hair_band(f, head_cy):
    """银发带（高马尾根部的箍）。"""
    r = HEAD_R
    band_y = head_cy - r * 1.10
    f.part([("rr", dict(xy=(CX - r * 0.42, band_y - r * 0.05,
                            CX + r * 0.42, band_y + r * 0.09), r=r * 0.05))],
           C("silver"), depth_r=r * 0.10, contrast=0.54)
    f.blend([("rr", dict(xy=(CX - r * 0.30, band_y - r * 0.03,
                             CX + r * 0.06, band_y + r * 0.03), r=r * 0.02))],
            C("silver_l"), alpha=0.85, depth_r=r * 0.03, contrast=0.0, cel=1)


def _ponytail_top(f, up, flip, head_cy, side):
    """高马尾：头顶银箍处竖起，往后斜上甩一小段再收尖。

    坑：早期画成一颗「丸子球」，看着像小和尚；立绘是**竖起再后甩的束发**。
    """
    r = HEAD_R
    hair = C("hair")
    if side:
        back = -flip
        f.part([("poly", dict(pts=[
            (CX + back * r * 0.10, head_cy - r * 1.00),
            (CX + back * r * 0.34, head_cy - r * 1.34),
            (CX + back * r * 0.72, head_cy - r * 1.44),
            (CX + back * r * 0.94, head_cy - r * 1.20),
            (CX + back * r * 0.80, head_cy - r * 1.00),
            (CX + back * r * 0.56, head_cy - r * 1.02),
            (CX + back * r * 0.30, head_cy - r * 0.84),
        ]))], hair, depth_r=r * 0.20, contrast=0.50)
        # 马尾内部亮面（否则整块死黑，像挂了只靴子）
        f.blend([("poly", dict(pts=[
            (CX + back * r * 0.30, head_cy - r * 1.16),
            (CX + back * r * 0.52, head_cy - r * 1.36),
            (CX + back * r * 0.78, head_cy - r * 1.30),
            (CX + back * r * 0.66, head_cy - r * 1.10),
        ]))], C("hair_l"), alpha=0.34, depth_r=r * 0.10, contrast=0.10)
        f.blend([("line", dict(pts=[
            (CX + back * r * 0.44, head_cy - r * 1.30),
            (CX + back * r * 0.30, head_cy - r * 1.02),
        ], width=1.4))], C("hair_d"), alpha=0.6, depth_r=1.2, contrast=0.08, cel=1)
        # 发梢分叉（避免整块斜板感）
        f.part([("poly", dict(pts=[
            (CX + back * r * 0.84, head_cy - r * 1.28),
            (CX + back * r * 1.10, head_cy - r * 1.16),
            (CX + back * r * 0.98, head_cy - r * 0.98),
            (CX + back * r * 0.82, head_cy - r * 1.02),
        ]))], hair, depth_r=r * 0.12, contrast=0.46)
        f.blend([("poly", dict(pts=[
            (CX + back * r * 0.40, head_cy - r * 1.32),
            (CX + back * r * 0.80, head_cy - r * 1.36),
            (CX + back * r * 0.70, head_cy - r * 1.18),
            (CX + back * r * 0.42, head_cy - r * 1.16),
        ]))], C("hair_l"), alpha=0.30, depth_r=r * 0.10, contrast=0.14)
        return

    # 正面 / 背面：银箍之上竖起的一束
    f.part([("poly", dict(pts=[
        (CX - r * 0.26, head_cy - r * 1.00),
        (CX - r * 0.20, head_cy - r * 1.52),
        (CX + r * 0.02, head_cy - r * 1.76),
        (CX + r * 0.30, head_cy - r * 1.46),
        (CX + r * 0.28, head_cy - r * 1.00),
    ]))], hair, depth_r=r * 0.20, contrast=0.54)
    f.blend([("poly", dict(pts=[
        (CX - r * 0.14, head_cy - r * 1.10),
        (CX - r * 0.08, head_cy - r * 1.48),
        (CX + r * 0.04, head_cy - r * 1.58),
        (CX + r * 0.10, head_cy - r * 1.14),
    ]))], C("hair_l"), alpha=0.30, depth_r=r * 0.08, contrast=0.0, cel=1)
def _back_hair(f, side, up, flip, head_cy):
    """脑后长发（在身体之后画）：侧面/背面是一大片垂到背的黑发，正面只在两肩露一点。"""
    r = HEAD_R
    hair = C("hair")
    if up:
        # 背视颅底（层 ①，在身体之前 —— 这样衣领与围巾能压在头发上）
        f.part([("ell", dict(xy=(CX - r * 0.72, head_cy - r * 1.10,
                                 CX + r * 0.72, head_cy + r * 0.22)))],
               hair, depth_r=r * 0.50, contrast=0.48, cel=4)
        f.blend([("ell", dict(xy=(CX - r * 0.40, head_cy - r * 1.06,
                                  CX + r * 0.62, head_cy - r * 0.56)))],
                C("hair_l"), alpha=0.24, depth_r=r * 0.20, contrast=0.12)
        # 背视：一大片垂到背的长发，但要「分股」而不是一整块黑罩
        f.part([("poly", dict(pts=[
            (CX - r * 0.62, head_cy - r * 0.34),
            (CX + r * 0.62, head_cy - r * 0.34),
            (CX + r * 0.70, head_cy + r * 0.30),
            (CX + r * 0.62, head_cy + r * 0.82),
            (CX + r * 0.40, head_cy + r * 1.18),
            (CX - r * 0.40, head_cy + r * 1.18),
            (CX - r * 0.62, head_cy + r * 0.82),
            (CX - r * 0.70, head_cy + r * 0.30),
        ]))], hair, depth_r=r * 0.50, contrast=0.50)
        # 中缝（把整块黑罩劈成左右两股）
        f.blend([("line", dict(pts=[
            (CX, head_cy - r * 0.30),
            (CX, head_cy + r * 1.14),
        ], width=2.2))], C("hair_d"), alpha=0.75, depth_r=2.0,
            contrast=0.10, cel=1)
        # 左右各一道亮边（发丝走向）
        for sgn in (-1, 1):
            f.blend([("line", dict(pts=[
                (CX + sgn * r * 0.26, head_cy + r * 0.20),
                (CX + sgn * r * 0.36, head_cy + r * 0.64),
                (CX + sgn * r * 0.28, head_cy + r * 1.04),
            ], width=1.5))], C("hair_l"), alpha=0.26, depth_r=r * 0.08,
                contrast=0.0, cel=1)
        return
    if side:
        back = -flip
        f.part([("poly", dict(pts=[
            (CX + back * r * 0.18, head_cy - r * 0.78),
            (CX + back * r * 1.00, head_cy - r * 0.28),
            (CX + back * r * 1.02, head_cy + r * 1.00),
            (CX + back * r * 0.76, head_cy + r * 1.52),
            (CX + back * r * 0.28, head_cy + r * 1.05),
        ]))], mix(hair, C("hair_d"), 0.28), depth_r=r * 0.32, contrast=0.56)
        return
    for sgn in (-1, 1):
        f.part([("poly", dict(pts=[
            (CX + sgn * r * 0.82, head_cy + r * 0.28),
            (CX + sgn * r * 1.08, head_cy + r * 0.58),
            (CX + sgn * r * 1.00, head_cy + r * 1.62),
            (CX + sgn * r * 0.78, head_cy + r * 1.26),
        ]))], hair, depth_r=r * 0.20, contrast=0.48)


def _sword(f, side, up, bob):
    """背后剑：细，斜挎在背；正面只露右侧一小截柄，侧面/背面露一段鞘。
    旧版让剑鞘从画面左下角穿出去，这里把长度收在身体轮廓内。"""
    if not (side or up):
        f.part([("line", dict(pts=[(CX + 24.0, SHOULDER_Y + bob + 3),
                                   (CX + 31.0, SHOULDER_Y + bob - 9)], width=3.6))],
               C("silver"), depth_r=2.8, contrast=0.54)
        f.part([("line", dict(pts=[(CX + 22.5, SHOULDER_Y + bob + 9),
                                   (CX + 27.0, SHOULDER_Y + bob + 2)], width=2.8))],
               hex2rgb("#6A5136"), depth_r=2.2, contrast=0.42)
        return
    if up:
        f.part([("line", dict(pts=[(CX - 19.0, SHOULDER_Y + bob + 38),
                                   (CX + 21.0, SHOULDER_Y + bob - 5)], width=4.0))],
               hex2rgb("#6A5136"), depth_r=3.2, contrast=0.46)
        f.part([("line", dict(pts=[(CX + 17.0, SHOULDER_Y + bob - 2),
                                   (CX + 23.0, SHOULDER_Y + bob - 9)], width=3.2))],
               C("silver"), depth_r=2.6, contrast=0.50)
        return
    f.part([("line", dict(pts=[(CX - 22.0, SHOULDER_Y + bob + 40),
                               (CX + 15.0, SHOULDER_Y + bob - 7)], width=3.8))],
           hex2rgb("#6A5136"), depth_r=3.0, contrast=0.46)
    f.part([("line", dict(pts=[(CX + 12.0, SHOULDER_Y + bob - 5),
                               (CX + 17.0, SHOULDER_Y + bob - 11)], width=3.0))],
           C("silver"), depth_r=2.4, contrast=0.48)


def _face(f, side, flip, head_cy, fx=None):
    """五官：细长上挑眼 + 粗剑眉 + 小鼻 + 抿嘴（真值 = 立绘脸部特写）。

    坑：第一版画的是「圆睁大眼 + 细弯眉」，那是萌系 Q 版；
    立绘是**窄长眼、眼尾上挑、眉毛粗而平直（剑眉）**，气质完全不同。
    """
    r = HEAD_R
    eye_y = head_cy + r * 0.06
    ink = C("ink")
    iris = C("eye")
    ax = CX if fx is None else fx   # 侧视时五官跟着脸中心走

    if side:
        sides = [flip]
        eye_dx = r * 0.14
        er = r * 0.100
    else:
        sides = [-1, 1]
        eye_dx = r * 0.40
        er = r * 0.133

    for sgn in sides:
        ex = ax + sgn * eye_dx
        # 眼白：横向长、纵向窄
        f.part([("ell", dict(xy=(ex - er * 1.52, eye_y - er * 0.60,
                                 ex + er * 1.52, eye_y + er * 0.66)))],
               np.array([250, 248, 246], np.float32),
               depth_r=er * 1.1, contrast=0.10, cel=2)
        # 虹膜
        f.part([("ell", dict(xy=(ex - er * 0.60, eye_y - er * 0.54,
                                 ex + er * 0.60, eye_y + er * 0.62)))],
               iris, depth_r=er * 0.86, contrast=0.66, cel=3)
        # 瞳孔
        f.part([("ell", dict(xy=(ex - er * 0.28, eye_y - er * 0.28,
                                 ex + er * 0.28, eye_y + er * 0.34)))],
               ink, depth_r=er * 0.40, contrast=0.20, cel=2)
        # 上眼睑：粗，压住虹膜上缘（眼睛才显细长）
        lid = [(ex - er * 1.60 + er * 3.20 * (i / 10.0),
                eye_y - er * 0.40 - er * 0.26 * math.sin(math.pi * (i / 10.0)))
               for i in range(11)]
        f.part([("line", dict(pts=lid, width=er * 0.58))], ink,
               depth_r=er * 0.26, contrast=0.10, cel=1)
        # 眼尾上挑
        f.part([("line", dict(pts=[
            (ex + sgn * er * 1.48, eye_y - er * 0.52),
            (ex + sgn * er * 2.02, eye_y - er * 0.90),
        ], width=er * 0.32))], ink, depth_r=er * 0.18, contrast=0.08, cel=1)
        # 高光（单点就够，多了变萌系）
        f.part([("ell", dict(xy=(ex - er * 0.12, eye_y - er * 0.30,
                                 ex + er * 0.28, eye_y + er * 0.04)))],
               np.array([255, 255, 255], np.float32),
               depth_r=er * 0.18, contrast=0.0, cel=1)
        # 剑眉：粗、直、内低外高
        by = eye_y - er * 1.86
        f.part([("line", dict(pts=[
            (ex - sgn * er * 0.58, by + er * 0.34),
            (ex + sgn * er * 0.50, by - er * 0.02),
            (ex + sgn * er * 1.58, by - er * 0.44),
        ], width=er * 0.44))], mix(C("hair"), ink, 0.30),
            depth_r=er * 0.30, contrast=0.18, cel=1)

    # 鼻
    if side:
        f.blend([("line", dict(pts=[(ax + flip * r * 0.44, head_cy + r * 0.28),
                                   (ax + flip * r * 0.40, head_cy + r * 0.44)],
                              width=r * 0.05))], hex2rgb("#C99A7E"),
                alpha=0.34, depth_r=r * 0.04, contrast=0.06, cel=1)
    else:
        f.blend([("line", dict(pts=[(CX, head_cy + r * 0.30),
                                   (CX + r * 0.05, head_cy + r * 0.48)],
                              width=r * 0.045))], hex2rgb("#C99A7E"),
                alpha=0.30, depth_r=r * 0.04, contrast=0.06, cel=1)

    # 嘴（抿着，很短）
    my = head_cy + r * 0.66
    if side:
        mp = [(CX + flip * r * 0.24, my),
              (CX + flip * r * 0.44, my + r * 0.015)]
    else:
        mp = [(CX - r * 0.10, my), (CX + r * 0.01, my + r * 0.035),
              (CX + r * 0.10, my)]
    f.part([("line", dict(pts=mp, width=r * 0.042))],
           hex2rgb("#8C4E48"), depth_r=r * 0.04, contrast=0.12, cel=1)
def build_sheet():
    """768x960 行走表（4 列 x 4 行，单帧 192x240）。"""
    sheet = Image.new("RGBA", (FW * COLS, FH * ROWS), (0, 0, 0, 0))
    for ri, d in enumerate(DIRS):
        for ci in range(COLS):
            sheet.alpha_composite(draw_char(d, ci, "walk"), (ci * FW, ri * FH))
    return sheet


def build_run_sheet():
    """1152x960 跑动表（6 列 x 4 行，单帧 192x240）。"""
    sheet = Image.new("RGBA", (FW * RUN_COLS, FH * ROWS), (0, 0, 0, 0))
    for ri, d in enumerate(DIRS):
        for ci in range(RUN_COLS):
            sheet.alpha_composite(draw_char(d, ci, "run"), (ci * FW, ri * FH))
    return sheet


def main():
    OUT_CHAR.mkdir(parents=True, exist_ok=True)
    preview = "--preview" in sys.argv
    only = None
    for a in sys.argv[1:]:
        if a.startswith("--only="):
            only = a.split("=", 1)[1]

    if only in (None, "walk"):
        sh = build_sheet()
        p = OUT_CHAR / "player_shenqingya.png"
        sh.save(p)
        print("saved", p.name, sh.size)

    if only in (None, "run"):
        rn = build_run_sheet()
        p2 = OUT_CHAR / "player_shenqingya_run.png"
        rn.save(p2)
        print("saved", p2.name, rn.size)

    if preview:
        for d in DIRS:
            im = draw_char(d, 0, "walk")
            im.resize((FW * 3, FH * 3), Image.LANCZOS).save(ROOT / ("_hd_%s_3x.png" % d))
        print("preview ->", ROOT)


if __name__ == "__main__":
    main()
