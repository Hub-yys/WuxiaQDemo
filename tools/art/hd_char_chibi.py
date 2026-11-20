# 【已停用 · 勿运行】这不是现役产线。现役是 `tools/art/hd_char_chibihead.py`
#   （立绘头 + 程序化 Q 版躯干，见 docs/DEVELOPMENT_LOG.md 第五之十二节）。
#   本文件保留仅供追溯：跑它会把 godot/assets/char/player_shenqingya*.png 覆盖成旧版。
"""【已停用 · 勿运行】

用户判决：「还是一坨屎，跟原主角也不像啊」。程序化二维色块拼贴，
数字（宽高比/面积占比）全达标但造型理解错，读作色块拼贴。
**现役产线是 `hd_char_chibihead.py`**。

--- 以下为原始说明 ---

主角沈青崖 · 二头身 Q 版精灵表生成器（当前现役产线）。

为什么换了做法（用户 m07044）：
    「你这个做的太抽象了，参考 dsh-pet 插件做的大肥鱼 2D 模型」

上一版（`hd_char_sheet.py`）是「立绘上半身 + 程序化长腿」，量出来的结果是
    宽高比 0.587、头占全高 24%（3.4 头身）、腿占 28%、轮廓中位 (46,52,67)
而 dsh-pet 的大肥鱼是
    宽高比 0.809、头占全高 50%（2 头身）、腿只占 10%（露小鞋）、轮廓中位 (73,75,72)
    亮度均值 129、暗部 p5=61（深色区域里仍能读出结构）
→ 「抽象」不是配色问题，是**比例 + 调子**问题。本项目 `docs/DESIGN.md:6` 一直写着
   「Q版、大头身、粗描边、柔和渐变」，是实现偏离了设计文档，不是文档错了。

本脚本做四件事，全部是量出来的：
 1. **分带重映射**：立绘按「头 / 躯干 / 衣摆」三段各自独立的竖向与横向倍率重排，
    头横 1.50×（放大到最宽）、躯干横 0.44×（收窄），于是头成为全身最宽处 —— 这是
    大肥鱼逐行宽度剖面 0.44~0.48 处 97~98% 的那个特征。
 2. **保留立绘自己的衣摆**：衣摆段整段映射下来，下摆的弧线与垂坠是原图的，不是切出来的。
 3. **抬暗部**：gamma 0.80 把接近纯黑的头发从 p5≈12 抬到 ≈55，深发里重新能读出分缕；
    不抬的话等比缩小后整块糊成黑面罩，这正是上一版「抽象」的第二个来源。
 4. **粗描边环**：alpha 膨胀后填浅墨色（56,50,62）压在底层，对齐大肥鱼的粗而浅的轮廓。

保留自上一版、仍然有效的机制：
  - 立绘 3.8° 前倾用 `_delean` 逐行错切扶正（否则头、裙口锚哪头都错一半）。
  - Live2D 式烘焙期 warp 形变（用户 m06674「像纸片人」）—— 上半身帧间差异 0% → 22%。
  - 腿只露在衣摆以下；背视换发。

输出契约（与 `godot/tests/verify_player_sheet.gd` 的 53 项断言对齐，不可改）：
    godot/assets/char/player_shenqingya.png      768×960   4 列 × 4 行，单帧 192×240
    godot/assets/char/player_shenqingya_run.png 1152×960   6 列 × 4 行，单帧 192×240
    行序：down / left / right / up
    帧底**不烘焙**地面阴影（运行时 `player.gd` 的 Shadow 节点已经有了一层）

用：
    python tools/art/hd_char_chibi.py            # 出两张表
    python tools/art/hd_char_chibi.py --preview  # 只出四方向预览图
"""

import math
import os
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT_DIR = os.path.join(APP, "godot", "assets", "char")
PORTRAIT = os.path.join(APP, "godot", "assets", "portrait", "shenqingya.png")

FW, FH = 192, 240
COLS, ROWS = 4, 4
RUN_COLS = 6
DIRS = ("down", "left", "right", "up")

# ---------------------------------------------------------------------------
#  立绘实测坐标（裁到 alpha bbox 后是 400×453）
# ---------------------------------------------------------------------------
P_HAIR_TOP = 14.0      # 发髻顶（整张立绘的 alpha 顶）
# 发髻下沿 = 发髻与颅顶之间最窄那一行（源 y34 w=28，两侧 w=40 → 28 → 53 的非单调谷）。
# 立绘的发髻是一颗 40×20 的小丸子，uniform 拉伸 2.0× 后变成 164×40 的横向大圆盘 ——
# 在真实 160px 下读作一顶**帽檐**，这是「不像大肥鱼」最刺眼的一处（`_dbg_nobh_down.png`
# 顶部那块深色扁盘）。所以发髻**不参与整头映射**，改为程序化重画（`_chibi_bun`）：
# 尺寸自己定、不会被 2× 放大，也就能稳稳压在颅顶上。
P_BUN_BOT = 34.0       # 发髻下沿 → 颅顶从这里开始映射
P_CHIN = 139.0         # 下巴
P_WAIST = 300.0        # 腰 / 裙起点
P_HEM = 361.0          # 衣摆实色下沿（362 起整行 alpha 峰值从 255 骤降到 243，之后是淡影）
P_AXIS_X = 138.0       # 扶正目标中轴
P_LEAN_SLOPE = -0.0676     # 立绘拟合 center(y) = -0.0676y + 150.22 → 3.8° 前倾
P_LEAN_INTERCEPT = 150.22

# ---------------------------------------------------------------------------
#  目标比例（帧坐标 192×240）—— ★ 全部按**原作精灵实测**换算，不照 dsh-pet 大肥鱼
# ---------------------------------------------------------------------------
# 原作 down 帧：全身 22×33 px（bbox x7..28 y15..47），逐行宽度
#   rel00-13 头（最宽 14px = 全宽 64%）→ rel14-22 躯干（15~18px）→
#   rel23-25 下摆（最宽 22px = 全宽 100%）→ rel26-33 腿（7~10px）。
# 三条铁律（这才是「像不像」的核心，配色只是第二层）：
#   ① 头高 = 14/33 = 42% → 2.36 头身，**不是**二头身
#   ② **下摆最宽**（100%），头只有 64% → A 字形，**不是**头最宽的蘑菇形
#   ③ 腿占 21%（7/33）
# `_HEM_PX`/`_W_PX` 是把原作的 22×33 等比放大到本帧的换算基准：
_W_PX = 138.0          # 原作全宽 22px → 本帧 138px（保持 22/33 的宽高比）
C_HEAD_TOP = 24.0      # 发顶
C_TOTAL_H = 164.0      # 头顶到衣摆（= 0.79 × 208 → 腿占 21%）
C_HEAD_H = 88.0        # 头高 = 42% × 208 → 2.36 头身（原位 120，二头身偏娃娃）
C_HEAD_HW = 44.0       # 头半宽 → 头宽 88px = 0.64 × _W_PX（原作 14/22）
C_NECK_Y = C_HEAD_TOP + C_HEAD_H   # 112.0 下巴/颈根，躯干轮廓从这开始
# ★ 衣摆必须在脚底**之上**留出可见的腿（原作 21% 是明确的腿，不是「裙下一双鞋」）。
C_FOOT_Y = 232.0       # 脚底基线（衣摆 188 → 露 44px 腿脚，占全高 21%）

# 头部横向：脸按「与竖向同一倍率」等比缩放（不拉宽），多出来的宽度全给两侧发翼。
# 立绘脸 41px 宽 / 头 81px 宽，等比到目标头高后脸约 39px、头约 78px，再把发翼各拉伸到
# 58.5px 半宽 —— 发是竖向纹理，拉宽不会失真；脸是识别点，横拉立刻变外星脸（踩过）。
C_FACE_GAIN = 1.00     # 脸相对等比的额外放大，1.00 = 完全不拉
# 脸宽 / 头宽。★ 原作实测：肤色行最宽 6px / 头宽 14px = **0.43**。
# 大肥鱼是 0.55、立绘是 0.65 —— 前几轮照大肥鱼取 0.55，脸就宽了一圈，
# 加上头发染成蓝色，正是「跟原主角不像」的直接原因。
C_FACE_W_RATIO = 0.70
# 脸高 / 头高。原作肤色行 rel08-12 共 5 行 / 头高 14 行 = **0.36**（上面全是刘海）。
# 取 0.50 留一点额头与前额：完全按 0.36 会让眼睛顶到刘海下沿。
C_FACE_H_RATIO = 0.50

# ---------------------------------------------------------------------------
#  姿态与形变（沿用上一版，幅度按「屏幕要动 4~5px」标定过）
#  帧 240 高在游戏里缩到 160px（k=0.667），屏幕位移 = 帧内位移 × 0.667
# ---------------------------------------------------------------------------
_WALK_POSES = (
    (+1.00, -1.00, 0.00, 0.00, 0.30),
    (+0.25, -0.25, 0.00, 1.00, 1.00),
    (-1.00, +1.00, 0.00, 0.00, 0.30),
    (-0.25, +0.25, 1.00, 0.00, 1.00),
)
_RUN_POSES = (
    (+1.00, -1.00, 0.00, 0.20, 0.35),
    (+0.45, -0.55, 0.10, 0.85, 1.00),
    (-0.10, +0.10, 0.55, 0.55, 0.55),
    (-1.00, +1.00, 0.20, 0.00, 0.35),
    (-0.45, +0.55, 0.85, 0.10, 1.00),
    (+0.10, -0.10, 0.55, 0.55, 0.55),
)

# (bend 侧弯px, squash 竖向挤压比, head 头部额外偏摆px, head_rot 头部旋转度, hem 衣摆甩动px)
_WALK_DEFORM = (
    (-6.0, +0.030, +2.4, -3.4, +3.0),
    (+0.0, -0.022, -1.3, +1.2, -1.6),
    (+6.0, +0.030, -2.4, +3.4, -3.0),
    (+0.0, -0.022, +1.3, -1.2, +1.6),
)
_RUN_DEFORM = (
    (-8.0, +0.042, +3.2, -4.6, +4.4),
    (+0.0, -0.036, -1.8, +1.8, -2.4),
    (+4.6, +0.016, -1.0, +1.6, -1.2),
    (+8.0, +0.042, -3.2, +4.6, -4.4),
    (+0.0, -0.036, +1.8, -1.8, +2.4),
    (-4.6, +0.016, +1.0, -1.6, +1.2),
)

# 形变锚点（帧坐标；chibi 上身已经按最终位置排好，所以就是绝对 y）
U_CHIN = C_HEAD_TOP + C_HEAD_H          # 132.0
U_NECK = U_CHIN - 16.0                  # 116.0  颈根 = 头部旋转枢轴
U_WAIST = C_HEAD_TOP + C_TOTAL_H * 0.80  # 187.6
U_HEM = C_HEAD_TOP + C_TOTAL_H          # 228.0
U_TOP = C_HEAD_TOP                      # 26.0

# ★★ 配色铁律：一律取原作精灵的实测色值，不许自己调。
# 基准 = `out_tex/sheets/TongYong/Hero_WuDang/RUN.png` 的 down 帧（50×50，全身 22×33 px），
# 逐行调色板统计见本文件头部「配色来源」一节。原主角 = 青蓝袍 + 纯黑发 + 暖棕肤色 +
# 腰间一条红饰带，**不是**白袍、**不是**蓝发、**不是**粉白脸 —— 前几轮照 dsh-pet 大肥鱼
# 抄成白袍蓝发，被用户当场否掉（m10416「跟原主角也不像啊」）。
C_PANTS = (29, 45, 70)        # #1D2D46 原作裤腿（深蓝黑），原 (86,100,134) 太亮
C_PANTS_D = (20, 32, 52)      # 更深一档
C_BOOT = (46, 37, 25)         # #2E2519 原作靴（暖深褐）
C_BOOT_L = (120, 110, 104)    # #786E68 靴面高光

# 程序化身体（`_chibi_body`）的配色 —— 取原作躯干/下摆分区统计的主色。
# 大肥鱼的身体是「几块干净大色块 + 一条明暗分界」，没有褶子；160px 下画褶只是噪音。
# 原作 torso 区（rel14-22）主色： #181818 描边 25% / #23799F 11% / #A7BEC2 10% /
# #113257 10% / #1CA5E1 8% / #265988 8%  →  青蓝为主、浅青白作内衬。
C_ROBE = (35, 121, 159)       # #23799F 青蓝长袍主体（原作 torso 最大非黑块）
C_ROBE_D = (17, 50, 87)       # #113257 袍子暗面（右侧）
C_TRIM = (28, 165, 225)       # #1CA5E1 亮青蓝滚边（原作最高饱和的蓝）
C_TRIM_D = (38, 105, 135)     # #266987 滚边内侧深一档
C_INNER = (167, 190, 194)     # #A7BEC2 浅青白内衬（原作 torso 第三大色）
C_HEM = (208, 229, 237)       # #D0E5ED 下摆浅青（原作 hem 区与背视最大色块）
C_HEM_D = (123, 156, 189)     # #7B9CBD 下摆暗面
C_SASH = (127, 43, 29)        # #7F2B1D 腰间红饰带（原作唯一的红）
C_SASH_L = (163, 74, 52)      # 红饰带高光
C_LACE = (208, 229, 237)      # 下摆浅青扇贝（原设计没有白蕾丝，用浅青）
C_NECK = (249, 201, 153)      # #F9C999 原作暖棕肤色（脖子）
C_NECK_D = (217, 137, 72)     # #D98948 肤色阴影

# 遗留常量：`_band_remap` 的 body 分支（`upper()` 已不再使用 —— 身体改由
# `_chibi_body()` 程序化绘制）仍引用它，保留定义以免 NameError。
C_BODY_HW_SRC = 60.0

FACE_SS = 4                     # 五官在 4× 画布上画再降采样，边缘才不锯齿
# 肤色取原作实测： #F9C999 主 / #D98948 阴影 / #995028 深影 —— 暖棕，不是粉白。
C_FACE_TOP = (249, 201, 153)    # #F9C999 额头
C_FACE_BOT = (230, 165, 108)    # 介于 #F9C999 与 #D98948 之间，下颌略暗
C_FACE_LINE = (153, 80, 40)     # #995028 鼻子那个点
C_FACE_SHADE = (217, 137, 72)   # #D98948 下巴底的一道淡影
C_EYE_LASH = (24, 24, 24)       # #181818 描边色，眼线用同一个黑
C_EYE_IRIS_T = (38, 105, 135)   # #266987 虹膜上缘（深青蓝，呼应袍子）
C_EYE_IRIS_B = (28, 165, 225)   # #1CA5E1 虹膜下缘（亮青蓝，模拟反光）
C_EYE_PUPIL = (17, 17, 17)
C_BROW = (46, 45, 45)           # #2E2D2D
C_MOUTH = (153, 80, 40)         # #995028
C_BLUSH = (240, 160, 120)       # 暖棕系腮红（原来偏粉）
HAIR_SS = 3
# 头发取原作实测：纯黑 #181818 占绝对多数 + 深灰层次 #2E2D2D / #4A4949 / #565555。
# **不是蓝发** —— 上一轮照大肥鱼染成 (62,72,118) 蓝，是把角色换掉了。
C_HAIR = (24, 24, 24)        # #181818 原作最大色块（135 px）
C_HAIR_D = (18, 18, 18)      # 更深的描边侧
C_HAIR_L = (74, 73, 73)      # #4A4949 高光带（原作头区第四色）
C_BUN = (46, 45, 45)         # #2E2D2D 发髻（比发团略亮一档，才有体积）
C_BUN_D = (24, 24, 24)
C_BUN_L = (86, 85, 85)       # #565555
# 银发箍：原作头顶那条是**浅青白发带** #EAFAFD / #ADD0D6，不是纯银灰。
C_BUN_BAND = (173, 208, 214)   # #ADD0D6
C_BUN_BAND_L = (234, 250, 253) # #EAFAFD

TONE_GAMMA = 0.78
TONE_CONTRAST = 1.06
TONE_LIFT = 6.0

_USE_CHIBI_FACE = True
_OUTLINE_GROW = 3
_OUTLINE_COLOR = (56, 50, 62)
_OUTLINE_STRENGTH = 0.90

_por = None
_chibi = None


# ---------------------------------------------------------------------------
#  立绘预处理
# ---------------------------------------------------------------------------
def portrait():
    """立图画布（已裁到 alpha bbox，400×453）。"""
    global _por
    if _por is None:
        im = Image.open(PORTRAIT).convert("RGBA")
        _por = im.crop(im.getchannel("A").getbbox())
    return _por


def _delean(im):
    """扶正立绘的 3.8° 站姿前倾（逐行水平错切）。

    立绘逐行「最大连通段中心」拟合出 center(y) = -0.0676y + 150.22（残差中位 1.16px），
    即头顶 x≈148 一路斜到衣摆口 x≈126。这是立绘本身的 contrapposto 构图。
    只锚一端的话另一端必然错开（锚裙口头偏左 11px、锚头裙口偏右 8.6px），
    所以先把这条斜线拉直，再统一以 P_AXIS_X 为中轴。
    """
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


def _half_profile(y_dst):
    """**躯干**目标轮廓半宽（帧坐标，像素量纲 —— 内部已乘 `FW*0.5`）。

    ★ 形状取自**原作精灵逐行实测**，不是大肥鱼：
    ```
    rel14-17 肩   15~16px  (68~73% 全宽 22px)
    rel18-22 躯干 17~18px  (77~82%)
    rel23-25 下摆 20~22px  (91~100%)   ← 最宽
    rel26-33 腿    7~10px
    ```
    所以这是 **A 字形（下摆最宽）**。而头只有 14px = 64% 全宽 —— **头不是最宽处**。
    前几轮照大肥鱼做成「头最宽的蘑菇形」（衣摆 0.76×96×2=146px < 头宽 164px），
    那是**另一个角色的剪影**，这正是用户说「跟原主角不像」的第一层原因。

    曲线（单位 FW/2=96，实测下摆全宽 22/22 = 1.00 → 但本帧 _W_PX=138，
    下摆半宽取 0.72×96 ≈ 69px = 138/2，正好等于 `_W_PX/2`）：
    """
    t = (y_dst - C_NECK_Y) / max(1.0, (C_HEAD_TOP + C_TOTAL_H) - C_NECK_Y)
    # ★ 形状按原作逐行宽度换算（原作全宽 22px = 本帧 138px → 半宽 69px = 0.72×96）：
    #   肩 15/22 = 68% → 半宽 0.49×96 = 47px
    #   躯干 17/22 = 77% → 半宽 0.55×96 = 53px
    #   下摆 22/22 = 100% → 半宽 0.72×96 = 69px   ← 唯一的「最宽」
    # 关键是**肩要窄、下摆要张**。上一版给 0.66/0.80（肩就已经接近满宽），
    # 于是整个身体从肩到下摆是一条直筒矩形，实测 rel15 宽 137px = 100% 全宽，
    # 而原作那一行只有 15px = 68% —— 这就是「像一块方砖」的来源。
    pts = ((0.00, 0.34),     # 颈根（收窄，露出脖子）
           (0.18, 0.49),     # 肩（原作 68%，**比下摆窄得多**）
           (0.62, 0.55),     # 躯干（原作 77%）
           (1.00, 0.72))     # 下摆（原作 100%，A 字张开）
    if t <= pts[0][0]:
        return pts[0][1] * FW * 0.5
    for i in range(1, len(pts)):
        t0, v0 = pts[i - 1]
        t1, v1 = pts[i]
        if t <= t1:
            f = (t - t0) / (t1 - t0)
            f = f * f * (3.0 - 2.0 * f)
            return (v0 + (v1 - v0) * f) * FW * 0.5
    return pts[-1][1] * FW * 0.5


def _face_range(row):
    """一行里「脸」的横向范围（返回 (x0, x1) 或 None）。

    判定用肤色：立绘的脸是唯一一块暖色（肤）像素，头发是近黑、衣料是白/蓝。
    中分长发会在脸两侧垂下来，所以只取肤色像素的**最大连通段**，避免把鬓发算进去。
    """
    r = row[:, 0]
    g = row[:, 1]
    b = row[:, 2]
    a = row[:, 3]
    skin = (a > 140) & (r > 150) & (r - b > 28) & (r - g > 12) & (g > b)
    idx = np.nonzero(skin)[0]
    if len(idx) < 3:
        return None
    segs = []
    s = prev = idx[0]
    for v in idx[1:]:
        if v - prev > 3:
            segs.append((s, prev))
            s = v
        prev = v
    segs.append((s, prev))
    big = max(segs, key=lambda t: t[1] - t[0])
    if big[1] - big[0] < 3:
        return None
    return (int(big[0]), int(big[1]))


HEAD_T_PEAK = 0.42      # 合成头轮廓最宽处的归一化高度（0=发顶，1=下巴）
HEAD_FILL = 1.32        # 头发横向「过量」倍率：让发量撑出圆轮廓，再被轮廓裁回来


def _head_mask_hw(t):
    """chibi 头的目标轮廓半宽（t: 0=发顶 → 1=下巴）。

    轮廓必须是**圆的**：发顶收、颅侧最宽（t≈HEAD_T_PEAK）、下颌收。这条曲线只决定
    「两侧发翼能张到多宽」，**不碰脸** —— 脸由 `_fit_head_row` 单独按等比映射，
    所以不会再出现「整行塞满 → 方盒子」或「脸被拉成宽扁外星脸」这两种翻车。

    与源图内容无关是刻意的：源图是写实窄长脸，它的逐行宽度不能直接决定 Q 版头型。
    """
    t = float(np.clip(t, 0.0, 1.0))
    if t < HEAD_T_PEAK:               # 发顶 → 颅侧最宽：四分之一椭圆（真正的圆顶）
        u = (HEAD_T_PEAK - t) / HEAD_T_PEAK
        return C_HEAD_HW * math.sqrt(max(0.0, 1.0 - u * u))
    u = (t - HEAD_T_PEAK) / (1.0 - HEAD_T_PEAK)
    return C_HEAD_HW * (1.00 - 0.32 * (u ** 1.6))     # 脸颊 → 下巴收窄


def _fit_head_uniform(row, sx, clip_hw):
    """头部行：**整行统一横向倍率**（不做逐行拉伸）+ 合成轮廓裁切。

    逐行按目标宽度拉伸会让同一行里脸和头发被拉成不同倍率，纹理上出现方向性
    拖影（看起来「糊 + 抽象」）。统一倍率只做一次等比横向拉伸，纹理一致；
    多出来的宽度由 `clip_hw` 的合成轮廓裁掉，于是头是**圆**的而不是方的。
    """
    a = row[:, 3]
    idx = np.nonzero(a > 64)[0]
    if not len(idx):
        return np.zeros((FW, row.shape[1]), np.float32)
    x_lo, x_hi = int(idx[0]), int(idx[-1]) + 1
    face = _face_range(row)
    axis_src = (face[0] + face[1] + 1) * 0.5 if face else (x_lo + x_hi) * 0.5
    out = _row_resample(row, sx, axis_src, FW * 0.5)
    xs = np.arange(FW, dtype=np.float32) + 0.5
    keep = np.abs(xs - FW * 0.5) <= clip_hw
    out[~keep] = 0.0
    return out


def _fit_head_row(row, half_target, face_half_target=None):
    """头部行：**脸按等比缩放，头发两翼单独拉宽**。

    这是本轮最关键的修正。单纯按行把整行塞进目标半宽，会让脸也被拉宽 ——
    立绘脸只有 41px 宽，而头要占 176px，等比就是 4.3× 横拉，脸立刻变成
    一张宽扁的「外星脸」（v5 第一版正是如此，4× 目检一眼就废）。

    大肥鱼的做法其实也不是把脸拉宽：它是**脸小、发量巨大**（脸宽约为发宽的
    1/4）。所以这里改成：脸段按竖向等比（不横向拉伸），把省下来的宽度全给
    两侧的发翼 —— 发是细节、拉宽不出错，脸是识别点、一点都不能变形。

    `face_half_target` 不传时按「源脸宽 × 竖向缩放」算（即脸完全不横向变形）。
    """
    a = row[:, 3]
    idx = np.nonzero(a > 64)[0]
    if not len(idx):
        return np.zeros((FW, row.shape[1]), np.float32)
    x_lo, x_hi = int(idx[0]), int(idx[-1]) + 1
    face = _face_range(row)

    if face is None:
        # 没有可见脸（发髻顶、后脑），整行平均拉宽
        src_half = max(1.0, (x_hi - x_lo) * 0.5)
        sx = float(np.clip(half_target / src_half, 0.30, 2.60))
        return _row_resample(row, sx, (x_lo + x_hi) * 0.5, FW * 0.5)

    out = np.zeros((FW, row.shape[1]), np.float32)
    xs = np.arange(FW, dtype=np.float32) + 0.5
    cx = FW * 0.5
    f0, f1 = face
    # 脸宽 = 源脸宽 × 头部竖向缩放 × C_FACE_GAIN。用竖向缩放而不是固定比例，
    # 是为了「脸绝不横向变形」：改头高时脸跟着等比变，不会突然变胖。
    c_head_vsx = C_HEAD_H / max(1.0, P_CHIN - P_HAIR_TOP)
    if face_half_target is None:
        face_half = max(6.0, (f1 - f0 + 1) * 0.5 * c_head_vsx * C_FACE_GAIN)
    else:
        face_half = max(6.0, float(face_half_target))
    face_half = min(face_half, half_target * 0.92)
    fx_mid = (f0 + f1 + 1) * 0.5
    s_face = float(np.clip(face_half / max(1.0, (f1 - f0 + 1) * 0.5), 0.30, 2.00))

    # 1) 脸段：以脸自身中轴等比映射到画面中轴两侧
    seg = np.abs(xs - cx) <= face_half
    sx_src = np.clip(fx_mid + (xs - cx) / s_face, 0.0, row.shape[0] - 1.001)
    x0 = np.floor(sx_src).astype(np.int32)
    x1 = np.minimum(x0 + 1, row.shape[0] - 1)
    fr = (sx_src - x0)[:, None]
    out[seg] = (row[x0] * (1.0 - fr) + row[x1] * fr)[seg]

    # 2) 发翼：源 [x_lo, f0] → 目标 [cx-face_half-half_target, cx-face_half]
    def wing(s0, s1, d0, d1):
        if d1 - d0 < 0.5 or s1 - s0 < 1:
            return
        n = int(round(d1 - d0))
        px = (np.linspace(d0, d1 - 1, n) + 0.5).astype(np.int32)
        ps = np.linspace(s0, s1 - 1, n)
        si0 = np.floor(ps).astype(np.int32)
        si1 = np.minimum(si0 + 1, row.shape[0] - 1)
        sf = (ps - si0)[:, None]
        vals = row[si0] * (1.0 - sf) + row[si1] * sf
        ok = (px >= 0) & (px < FW)
        out[px[ok]] = vals[ok]

    left_edge = int(round(cx - half_target))
    right_edge = int(round(cx + half_target))
    face_l = int(round(cx - face_half))
    face_r = int(round(cx + face_half))
    wing(x_lo, f0, left_edge, face_l)
    wing(f1 + 1, x_hi, face_r, right_edge)
    return out


def _row_resample(row, sx, axis_src, axis_dst):
    """沿一行横向反查采样（以人物中轴对齐），双线性。"""
    w_src = row.shape[0]
    xs = np.arange(FW, dtype=np.float32)
    src_x = axis_src + (xs + 0.5 - axis_dst) / sx
    src_x = np.clip(src_x, 0.0, w_src - 1.001)
    x0 = np.floor(src_x).astype(np.int32)
    x1 = np.minimum(x0 + 1, w_src - 1)
    f = (src_x - x0)[:, None]
    return row[x0] * (1.0 - f) + row[x1] * f


def _main_only(row, min_alpha=64, gap=4):
    """只保留一行里最大的连通段（其余置 0）。

    立绘腰以下有两条甩出去的长袖飘带（源 y330 处三连通段：主段 133px、两侧 30~40px），
    缩到 Q 版体型后会变成脚边两块飘浮色块。
    """
    a = row[:, 3]
    idx = np.nonzero(a > min_alpha)[0]
    if not len(idx):
        return row
    segs = []
    s = prev = idx[0]
    for v in idx[1:]:
        if v - prev > gap:
            segs.append((s, prev))
            s = v
        prev = v
    segs.append((s, prev))
    big = max(segs, key=lambda t: t[1] - t[0])
    pad = np.zeros_like(a)
    pad[max(0, big[0] - 1):min(len(a), big[1] + 2)] = 1.0
    return row * pad[:, None]


def _fit_row(row, half_target):
    """把一行「塞进」目标半宽：按该行自身主体宽度算出横向倍率，再居中对齐采样。

    逐行倍率（而不是整体一个倍率）是必须的：立绘的肩膀在 y139→y160 之间从 116px
    爆到 181px，而同一角色的裙摆只有 148px。整体缩小会保留这个「上宽下窄」，
    与 chibi「头宽、肩窄、裙摆略张」正好相反。
    倍率夹在 [0.30, 1.90]，避免源行很窄时（如 y260 只有 102px）被过度放大。
    """
    a = row[:, 3]
    idx = np.nonzero(a > 64)[0]
    if not len(idx):
        return row
    segs = []
    s = prev = idx[0]
    for v in idx[1:]:
        if v - prev > 4:
            segs.append((s, prev))
            s = v
        prev = v
    segs.append((s, prev))
    big = max(segs, key=lambda t: t[1] - t[0])
    src_half = max(1.0, (big[1] - big[0] + 1) * 0.5)
    sx = float(np.clip(half_target / src_half, 0.30, 2.60))
    return _row_resample(row, sx, (big[0] + big[1] + 1) * 0.5, FW * 0.5)


def _body_window(row, src_hw):
    """躯干行：只保留中轴两侧 `src_hw` 以内的像素（叉腰的手臂全部砍掉）。

    立绘是**双手叉腰**（akimbo）姿势：肤色实测两只手都在腰侧，最宽行 y252 跨 260px
    （`_delean` 后的源坐标）。直接把这一行等比缩进 chibi 躯干，那两只横向伸出的
    前臂就在腰上连成一条**深色横板**，读作「腰里横着一根杠」—— 这是「太抽象」的
    最后一个显性来源（`_dbg_bodyunif_down.png` 中间那条）。

    chibi 的身体不需要手（大肥鱼的短身体上只有袖子），所以这里用一个固定半宽窗口
    把胳膊裁掉，只留躯干本身的衣料纹理；外形仍然由 `_half_profile` 独家决定。
    """
    a = row[:, 3]
    xs = np.arange(row.shape[0], dtype=np.float32) + 0.5
    out = row.copy()
    out[np.abs(xs - P_AXIS_X) > src_hw] = 0.0
    return out


def _fit_body_uniform(row, sx, clip_hw, axis_src):
    """躯干行：**整段统一横向倍率** + 按 `_half_profile` 裁外缘。

    和头部是同一个教训（见 `_fit_head_uniform`）：逐行按目标宽度拉伸，会让每一行
    的纹理被压成不同比例，衣褶/围巾/袖口这些斜向细节就变成一片横向条纹
    —— 上一版躯干正是这样，读作「一块花布」。

    统一倍率只做一次等比拉伸，纹理是连续的；超出身形轮廓的部分直接裁掉，
    外形由 `_half_profile` 独家决定（粗描边随后会沿着这条轮廓走）。
    """
    a = row[:, 3]
    if not (a > 64).any():
        return np.zeros((FW, row.shape[1]), np.float32)
    out = _row_resample(row, sx, axis_src, FW * 0.5)
    xs = np.arange(FW, dtype=np.float32) + 0.5
    out[np.abs(xs - FW * 0.5) > clip_hw] = 0.0
    return out


def _band_remap(p, bands):
    """按 bands = [(src_y0, src_y1, dst_y0, dst_y1, mode), ...] 分段重采样到 FW×FH。

    mode: "head" = 整行统一倍率 + 合成圆轮廓裁切（`_fit_head_uniform`）；
          "body" = 整段统一倍率（`_band_uniform`）。
    """
    src = np.asarray(p).astype(np.float32)
    h_p = src.shape[0]
    out = np.zeros((FH, FW, 4), np.float32)

    # 头的统一横向倍率。
    #
    # 取头段（发顶 .. 颅侧下沿）**逐行最大半宽**做统一倍率，整个头一次性等比拉伸，
    # 纹理因此保持连续（不会有横向拖影），脸也跟着同倍率长，脸/头宽的比例不变。
    #
    # 被测范围的上界必须停在「肩线张开之前」：立绘从 y≈125 起肩膀开始外扩
    # （y115 w=83 → y125 w=91 → y135 w=111 → y139 w=120），如果把下巴行也算进
    # 峰值，peak_hw 会被肩膀的 60px 顶住，倍率被压到 1.4×，颅侧最宽行（y82 w=81）
    # 只放大到 114px —— 头填不满合成轮廓，全身宽高比掉到 0.68（大肥鱼 0.81）。
    # 之前踩过这个坑，所以峰值范围明确停在 P_CHIN - 20。
    #
    # 被否决的其他做法（都试过，别再回头）：
    #   ① 逐行塞满 → 同一行里脸和头发被拉成不同倍率，脸上出现方向性拖影；
    #   ② 按「轮廓峰值行」单点反推 → 那行源半宽只有 32px，算出 2.56×，
    #      脸被横拉 2.5 倍，脸宽占到头的 81%（大肥鱼 55%），一眼废；
    #   ③ 脸等比 + 发翼单独拉宽 → 发翼被拉成一片横向条纹，像糊了拖影。
    a_all = src[:, :, 3]
    y0h, y1h = int(P_BUN_BOT), int(P_CHIN - 20.0)
    peak_hw = 1.0
    for i in range(y0h, min(y1h, src.shape[0])):
        idx = np.nonzero(a_all[i] > 64)[0]
        if len(idx):
            peak_hw = max(peak_hw, (idx.max() - idx.min() + 1) * 0.5)
    head_sx = float(np.clip(C_HEAD_HW / peak_hw, 0.30, 3.20)) * HEAD_FILL

    for (s0, s1, d0, d1, mode) in bands:
        n_out = max(1, int(round(d1 - d0)))
        for i in range(n_out):
            ty = int(round(d0 + i))
            if ty < 0 or ty >= FH:
                continue
            f = (i + 0.5) / n_out
            sy = s0 + f * (s1 - s0)
            y0 = int(np.floor(sy))
            y1 = min(y0 + 1, h_p - 1)
            w_ = sy - y0
            row = src[y0] * (1.0 - w_) + src[y1] * w_
            if mode == "head":
                t = (ty - C_HEAD_TOP) / max(1.0, C_HEAD_H)
                # 头段用**统一倍率**：纹理连续，不会出现横向拖影。
                #
                # 试过「逐行塞满圆轮廓」：外形确实干净了，但每一行的拉伸比都不一样，
                # 头发被摊成一片横向条纹（`_dbg_h2_down.png` 一眼可见），比扇贝台阶更糟。
                # 统一倍率下圆轮廓只能把外缘削一刀，剩下的缺口交给垫底的 `_back_hair`
                # 那团光滑发量去补 —— 外形由发团决定，内部纹理由立绘决定，各管一头。
                hr = _fit_head_uniform(row, head_sx, C_HEAD_HW)
                xs = np.arange(FW, dtype=np.float32) + 0.5
                hr[np.abs(xs - FW * 0.5) > _head_mask_hw(t)] = 0.0
                out[ty] = hr
            else:
                # `_delean` 已经把每一行的中轴搬到 P_AXIS_X，所以这里是常量锚点。
                # `_body_window` 砍掉叉腰的手臂 —— 否则那两只前臂会在腰上连成一条深色横板。
                out[ty] = _fit_body_uniform(_body_window(row, C_BODY_HW_SRC), body_sx,
                                            _half_profile(ty), P_AXIS_X)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")


def _chibi_body():
    """程序化画二头身的身体：几块干净的大色块，不画衣褶。

    立绘的躯干是成年人 + 双手叉腰 + 满身斜褶，压进 chibi 轮廓后必然变成一块
    横向条纹的皱布（这是「太抽象」在身体上的表现）。大肥鱼的身体恰恰相反 ——
    白袍、青蓝交领、深蓝腰带、带蕾丝边的裙摆，全是**大色块 + 一条明暗分界**，
    160px 屏幕上根本不需要褶子。所以身体整块改画。

    配色沿用立绘：白袍 / 青蓝滚边 / 深蓝腰带 / 银护肩，保证和头是同一个角色。
    """
    SS = 3
    W, H = FW * SS, FH * SS
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)

    def px(v):
        return v * SS

    cx = FW * 0.5
    hem = C_HEAD_TOP + C_TOTAL_H          # 212
    waist = C_HEAD_TOP + C_TOTAL_H * 0.80  # 187.6
    neck = C_NECK_Y                        # 144

    # 躯干轮廓：直接采样 `_half_profile`，保证外形和设计里的曲线一致
    # （颈 0.42 → 肩 0.56 → 腰 0.68 → 衣摆 0.76，单位 FW/2）。
    def poly_body(y0, y1):
        pts_l, pts_r = [], []
        steps = 28
        for i in range(steps + 1):
            y = y0 + (y1 - y0) * i / steps
            hw = _half_profile(y)
            pts_l.append((px(cx - hw), px(y)))
            pts_r.append((px(cx + hw), px(y)))
        return pts_l + pts_r[::-1]

    # 1) 白袍主体（颈根 → 衣摆）
    robe = poly_body(neck - 4.0, hem)
    d.polygon(robe, fill=C_ROBE + (255,))

    # 2) 右侧暗面（光从左上来）：沿轮廓取右半边，压一层阴影
    sh = [(px(cx + _half_profile(neck - 4.0 + (hem - neck + 4.0) * i / 20.0)),) for i in range(0)]
    shade_pts = []
    steps = 24
    for i in range(steps + 1):
        y = neck - 4.0 + (hem - neck + 4.0) * i / steps
        shade_pts.append((px(cx + _half_profile(y) * 0.30), px(y)))
    for i in range(steps, -1, -1):
        y = neck - 4.0 + (hem - neck + 4.0) * i / steps
        shade_pts.append((px(cx + _half_profile(y)), px(y)))
    d.polygon(shade_pts, fill=C_ROBE_D + (255,))

    # 3) 交领：原作是**浅青白内衬 (#A7BEC2/#D0E5ED) 夹在两道青蓝滚边中间**的 V 字。
    #
    # 顺序很重要：先把浅青白的 V 形内衬整块填上，再在它两边各画一道亮青蓝滚边，
    # 最后压一条更深的细线当衣褶。反过来画会把内衬盖住，胸口变成一块纯青。
    v_top = neck + 2.0
    v_bot = waist - 6.0
    span = 30.0
    for sgn in (-1, 1):
        inner = [(px(cx - sgn * span * 0.92), px(v_top)),
                 (px(cx - sgn * span * 0.06), px(v_bot)),
                 (px(cx + sgn * span * 0.20), px(v_bot)),
                 (px(cx + sgn * span * 0.30), px(v_top))]
        d.polygon(inner, fill=C_INNER + (255,))
    for sgn in (-1, 1):
        a = (px(cx - sgn * span * 0.94), px(v_top))
        b = (px(cx - sgn * span * 0.10), px(v_bot))
        d.line([a, b], fill=C_TRIM + (255,), width=int(7.0 * SS * 1.55))
    # 领口内衬（深一点的一条细线，压在两条滚边中间）
    for sgn in (-1, 1):
        a = (px(cx - sgn * span * 0.90), px(v_top + 2.0))
        b = (px(cx - sgn * span * 0.12), px(v_bot - 1.0))
        d.line([a, b], fill=C_TRIM_D + (230,), width=int(1.6 * SS))

    # 4) 腰间红饰带（原作唯一的红 #7F2B1D）+ 上方一道浅青压边。
    #
    # 原作腰带是「深红饰带 + 浅色束带」两层，不是一条深蓝横杠。红只在腰这一圈出现，
    # 在 160px 屏幕上正是那一点红让人认出「这是原主角」。
    bh = 4.6
    d.rectangle([px(cx - _half_profile(waist) - 0.5), px(waist - bh),
                 px(cx + _half_profile(waist) + 0.5), px(waist + bh)],
                fill=C_SASH + (255,))
    d.rectangle([px(cx - _half_profile(waist) - 0.5), px(waist - bh),
                 px(cx + _half_profile(waist) + 0.5), px(waist - bh + 1.1)],
                fill=C_SASH_L + (255,))
    # 腰带上下各压一道浅青束带（原作 hem 区第三色 #D0E5ED）
    for yy in (waist - bh - 1.5, waist + bh + 0.2):
        d.rectangle([px(cx - _half_profile(waist) - 0.5), px(yy),
                     px(cx + _half_profile(waist) + 0.5), px(yy + 1.3)],
                    fill=C_HEM + (255,))

    # 5) 裙摆：原作的裙是**浅青下摆 (#D0E5ED) + 亮青蓝压边 (#1CA5E1)**，
    #    没有白色蕾丝扇贝 —— 之前那串白扇贝是照大肥鱼抄的，属于另一种设计。
    trim_h = 4.0
    d.rectangle([px(cx - _half_profile(hem) - 0.5), px(hem - trim_h),
                 px(cx + _half_profile(hem) + 0.5), px(hem)], fill=C_HEM + (255,))
    # 下摆最底一条亮青蓝边（原作 hem 区第二大色 #1CA5E1 占 21%）
    d.rectangle([px(cx - _half_profile(hem) - 0.5), px(hem - 1.8),
                 px(cx + _half_profile(hem) + 0.5), px(hem)], fill=C_TRIM + (255,))
    # 下摆内侧褶影：一条横向的浅青暗面，让下摆不是一块纯色板
    d.rectangle([px(cx - _half_profile(hem - trim_h - 6.0) - 0.5), px(hem - trim_h - 6.0),
                 px(cx + _half_profile(hem - trim_h - 6.0) + 0.5), px(hem - trim_h - 1.0)],
                fill=C_HEM_D + (255,))

    # 6) ★ 手臂：**贴在轮廓边缘的两条宽袖 + 红褐护腕 + 露出的手**。
    #
    # 前几版有两个致命错误，叠起来导致「手臂完全看不见」：
    #   ① 位置写 `_ax = cx + sgn*half_profile(mid) - sgn*5.0` —— 往内缩了 5px，
    #      整条胳膊埋在袍子里，只剩颜色差，160px 下彻底消失；
    #   ② 用 `C_ROBE` 同色填充，和袍子之间没有分界线。
    # 原作放大 12 倍看得很清楚：双臂是**贴在躯干左右边缘**的两条竖袖，袖外侧就是
    # 角色轮廓，袖口有一段红褐色（#7F2B1D 系）护腕，手露在腰线附近。
    # 所以这里让手臂的外缘**就是** `_half_profile`，内侧画一条暗缝把它和袍子切开。
    _arm_top = neck + 3.0
    _arm_bot = waist + 4.0
    for sgn in (-1, 1):
        def _outer(yy, _sgn=sgn):
            return cx + _sgn * _half_profile(yy)

        _aw = 6.2          # 袖宽（躯干半宽约 40px → 袖占 15%）
        # 袖子本体：外缘贴轮廓，内缘往里收 _aw
        _pts = []
        _steps = 12
        for i in range(_steps + 1):
            yy = _arm_top + (_arm_bot - _arm_top) * i / _steps
            _pts.append((px(_outer(yy)), px(yy)))
        for i in range(_steps, -1, -1):
            yy = _arm_top + (_arm_bot - _arm_top) * i / _steps
            _pts.append((px(_outer(yy) - sgn * _aw), px(yy)))
        d.polygon(_pts, fill=C_ROBE + (255,))
        # 内侧暗缝：把袖子和袍子切开（这条线是「看得见手臂」的关键）
        for i in range(_steps + 1):
            yy = _arm_top + (_arm_bot - _arm_top) * i / _steps
            d.line([(px(_outer(yy) - sgn * _aw), px(yy)),
                    (px(_outer(yy) - sgn * _aw), px(yy + 3.0))],
                   fill=C_ROBE_D + (255,), width=max(1, int(1.3 * SS)))
        # 袖口红褐护腕（原作 #7F2B1D 那一点红，在袖口不是腰带）
        d.rectangle([px(min(_outer(_arm_bot), _outer(_arm_bot) - sgn * _aw)),
                     px(_arm_bot - 5.0),
                     px(max(_outer(_arm_bot), _outer(_arm_bot) - sgn * _aw)),
                     px(_arm_bot)], fill=C_SASH + (255,))
        # 手：袖口下方一小块暖棕肤色（原作 rel22-23 那一截肤色）
        _hx2 = _outer(_arm_bot) - sgn * _aw * 0.5
        d.ellipse([px(_hx2 - 3.2), px(_arm_bot + 0.4), px(_hx2 + 3.2), px(_arm_bot + 6.6)],
                  fill=C_NECK + (255,))
        d.arc([px(_hx2 - 3.2), px(_arm_bot + 0.4), px(_hx2 + 3.2), px(_arm_bot + 6.6)],
              200, 340, fill=C_NECK_D + (210,), width=int(1.2 * SS))

    # 7) 脖子（被下巴盖住一半，露出来的部分算皮肤）
    d.rectangle([px(cx - 13.0), px(neck - 8.0), px(cx + 13.0), px(neck + 7.0)],
                fill=C_NECK + (255,))
    d.polygon([(px(cx - 13.0), px(neck - 8.0)), (px(cx + 13.0), px(neck - 8.0)),
               (px(cx + 13.0), px(neck - 2.0)), (px(cx - 13.0), px(neck - 2.0))],
              fill=C_NECK_D + (255,))

    # 8) 手已经在第 6 步里和袖子一起画了（`_hy`/`_ax`），这里不再另画一手。

    return lay.resize((FW, FH), Image.LANCZOS)


def _recolor_hair(img):
    """把立绘头发的**颜色**换成平滑的 cel 色阶，只保留它的 alpha 形状。

    为什么不能只做颜色重映射：立绘头发是暖棕色的**写实发丝**（每根都带自己的
    高光与阴影），横向拉伸 2 倍后变成一片「草垛」——160px 屏幕上读作一团带
    横向条纹的褐色噪点。只按亮度重映射到灰阶，条纹还在（实测过，仍然像干草）。
    大肥鱼的头发相反：两三个平滑色阶的大色块，看不出单根发丝。

    所以这里**丢掉纹理、只留形状**：用「离轮廓边缘多远」当明暗坐标
    （`_hair_depth` 连续腐蚀 5 次近似距离场），边缘压暗、内部提亮、左上角再
    加一道斜向高光。刘海的形状与鬓发走势是设计真值，必须保留；颜色可以整片重画。
    """
    arr = np.asarray(img).astype(np.float32)
    r, g, b, al = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2], arr[:, :, 3]
    # 肤色判据比 `_face_mask` 更严：这里只是**排除脸**，不需要把脸的每个暗部都算进来。
    # 旧判据 r>138 会把立绘头发里的暖棕发丝高光（实测 (150,120,90) 一线）也判成皮肤，
    # 于是两鬓留下几撮没被染色的棕色碎块（`_chk_head10.png` 太阳穴旁那两团）。
    # 脸本身是 (237,200,174)~(252,230,209)，收紧到 r>175 / r-b>30 仍能整块保住。
    skin = (al > 90) & (r > 175) & (r - b > 30) & (r - g > 8) & (g > b)
    # ★ 必须再乘一个「脸所在的椭圆」：立绘的暖棕发丝高光与皮肤在 RGB 上完全
    # 同判据（红通道高、红减蓝大），只靠颜色分类会在两颊外侧留下一撮撮没被染色
    # 的棕色噪点。但窗口又不能太小 —— 窗口比脸窄时，额头的皮肤会被当头发染色，
    # 于是 `_face_mask` 在额头上找不到肤色，脸的上沿被削成一条直线（实测 `_dbg_b16`）。
    # 所以用一个**略大于脸的椭圆**（脸宽 0.55 头宽 → 这里给 0.68 留余量）。
    yy_g = np.arange(FH, dtype=np.float32)[:, None]
    xx_g = np.arange(FW, dtype=np.float32)[None, :]
    # ★ 窗口必须按**真实脸框**给，不能用「从发髻到脖子」那种大椭圆。
    # 早前用 `((C_HEAD_TOP+34+C_NECK_Y)/2, (C_NECK_Y-C_HEAD_TOP-34)*0.62)` 得到的
    # 椭圆上沿在 y≈48，而 `C_FACE_H_RATIO=0.62` 之后真实脸顶在 y≈70 —— 中间那 22px
    # 属于刘海，窗口却把它判成皮肤，于是刘海正中留下一条暖棕高光（实测 y=57 处
    # x=87..92 的颜色 (179,137,103)），8× 目检读作「额头上两道土黄划痕」。
    fy_bot_w = float(C_NECK_Y)
    fy_top_w = fy_bot_w - C_HEAD_H * C_FACE_H_RATIO
    cy_f = (fy_top_w + fy_bot_w) * 0.5
    hh_f = max(1.0, (fy_bot_w - fy_top_w) * 0.5 * 1.06)   # 上下各留 3% 余量
    win = (((xx_g - FW * 0.5) / (C_HEAD_HW * C_FACE_W_RATIO * 1.10)) ** 2
           + ((yy_g - cy_f) / hh_f) ** 2) < 1.0
    skin = skin & win
    hair = (al > 40) & (~skin)
    if not hair.any():
        return img

    # 连续 5 次 MinFilter(3) ≈ 到边缘的棋盘距离（每次腐蚀 1px）
    m = Image.fromarray(np.where(hair, 255, 0).astype(np.uint8), "L")
    depth = np.zeros((FH, FW), np.float32)
    cur = m
    for i in range(1, 6):
        cur = cur.filter(ImageFilter.MinFilter(3))
        d = np.asarray(cur).astype(np.float32) / 255.0
        depth = np.maximum(depth, d * i)
    depth = np.clip(depth / 4.0, 0.0, 1.0)
    # 内部再平滑一点，避免 5 级台阶读成同心环
    depth = np.asarray(
        Image.fromarray((depth * 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(2.2))
    ).astype(np.float32) / 255.0

    yy = np.arange(FH, dtype=np.float32)[:, None]
    xx = np.arange(FW, dtype=np.float32)[None, :]
    # 左上斜向高光：头顶偏左最亮，向右下衰减
    hl = np.clip(1.0 - ((xx - FW * 0.30) / (FW * 0.62)) ** 2 - ((yy - C_HEAD_TOP - 24.0) / (C_HEAD_H * 0.85)) ** 2, 0.0, 1.0)

    c0 = np.array(C_HAIR_D, np.float32)   # 边缘
    c1 = np.array(C_HAIR, np.float32)     # 主体
    c2 = np.array(C_HAIR_L, np.float32)   # 高光

    t = depth[..., None]
    base = c0 + (c1 - c0) * t
    base = base + (c2 - base) * (hl[..., None] * t * 0.80)
    for k in range(3):
        arr[:, :, k] = np.where(hair, base[:, :, k], arr[:, :, k])
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")


def upper():
    """立绘 → 二头身 Q 版上身（已排在帧内的最终位置，含头）。

    头用立绘（`_band_remap` 头段）；**身体改为程序化绘制**（`_chibi_body`）。

    为什么身体不能再用立绘：立绘是双手叉腰的成年人半身像，躯干上全是斜向衣褶与
    腰带流苏。把它压进 chibi 轮廓，无论用统一倍率还是逐行倍率，那些斜褶都会被
    重新采样成一片**横向条纹**，读作「一块皱布」（`_dbg_arm_down.png` 那段腰腹）。
    大肥鱼的身体恰恰相反：**几块干净的大色块**（白袍、蓝领、深蓝腰带、蕾丝裙边），
    160px 下一条褶子都不需要。所以这里把身体整块换掉 —— 立绘只贡献头。
    """
    global _chibi
    if _chibi is not None:
        return _chibi
    p = _delean(portrait())
    bands = [
        # 头段从**发髻下沿**开始，发髻本身不参与映射 —— 那颗 40×20 的小丸子被
        # uniform 2.0× 放大后成为 164×40 的横向大圆盘，在 160px 下读作「帽檐」。
        # 发髻并进 `_back_hair` 那团发量里重画（尺寸自己定，不会被放大）。
        (P_BUN_BOT, P_CHIN, C_HEAD_TOP, C_NECK_Y, "head"),
    ]
    head = _band_remap(p, bands)
    head = _recolor_hair(head)
    body = _chibi_body()
    body.alpha_composite(head)      # 头压在身体上，下巴盖住脖子
    _chibi = body
    return _chibi


def upper_x():
    """上身左上角 x。chibi 上身已经是整帧画布，横向居中done在里面，恒为 0。"""
    return 0


def head_box():
    """头在帧内的 bbox (x0, y0, x1, y1) —— 背视换发要用真实尺寸，不能用魔法数。"""
    a = np.asarray(upper())[:, :, 3]
    top = int(C_HEAD_TOP) - 2
    bot = int(C_HEAD_TOP + C_HEAD_H) + 2
    sub = a[max(0, top):min(FH, bot)]
    ys, xs = np.nonzero(sub > 128)
    if not len(xs):
        return (FW // 2 - 40, int(C_HEAD_TOP), FW // 2 + 40, int(C_HEAD_TOP + C_HEAD_H))
    return (int(xs.min()), int(ys.min()) + top, int(xs.max()) + 1, int(ys.max()) + 1)


# ---------------------------------------------------------------------------
#  调子：抬暗部 + 加对比（对齐大肥鱼 lum_mean 129 / p5 61）
# ---------------------------------------------------------------------------
def tone(img, gamma=TONE_GAMMA, contrast=TONE_CONTRAST, lift=TONE_LIFT):
    """立绘的头发接近纯黑，等比缩小后整块糊成黑面罩 —— 这是「抽象」的第二个来源。

    gamma 0.78 把 p5 从 ~12 抬到 ~55，深发里重新能读出分缕；再补一点对比把
    高光顶回来（否则整幅发灰）。只作用于 RGB，alpha 原样保留。
    """
    a = np.asarray(img).astype(np.float32)
    rgb = a[:, :, :3]
    g = 255.0 * np.power(np.clip(rgb, 0, 255) / 255.0, gamma)
    a[:, :, :3] = np.clip((g - 128.0) * contrast + 128.0 + lift, 0, 255)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


# ---------------------------------------------------------------------------
#  Live2D 式烘焙期形变（用户 m06674「这像个纸片人一样」/ m06682「参考live2d?」）
# ---------------------------------------------------------------------------
def _grid_sample(src, xs, ys):
    """反向双线性采样。src 是 HxWx4 float32，xs/ys 是输出网格上的源坐标。"""
    h, w = src.shape[:2]
    xs = np.clip(xs, 0.0, w - 1.001)
    ys = np.clip(ys, 0.0, h - 1.001)
    x0 = np.floor(xs).astype(np.int32)
    y0 = np.floor(ys).astype(np.int32)
    fx = (xs - x0)[..., None]
    fy = (ys - y0)[..., None]
    x1 = np.minimum(x0 + 1, w - 1)
    y1 = np.minimum(y0 + 1, h - 1)
    top = src[y0, x0] * (1.0 - fx) + src[y0, x1] * fx
    bot = src[y1, x0] * (1.0 - fx) + src[y1, x1] * fx
    return top * (1.0 - fy) + bot * fy


def _warp_upper(layer, bend=0.0, squash=0.0, head=0.0, head_rot=0.0, hem=0.0):
    """对整层上身算连续位移场再反向采样（Live2D warp deformer 的做法）。

    不切件，所以头发/围巾/衣摆会跟着一起弯，不会出现拆件接缝。
    五项位移场：
      bend      整体侧弯，(1-t)^1.55 加权 → 衣摆不动、头顶摆幅最大（脚站地上，上身摆）
      head      头部额外偏摆，smoothstep 加权 → 头比躯干多走一点，产生滞后/惯性
      head_rot  头部绕颈点旋转（度），只作用于头部权重区
      hem       衣摆横向甩动，只在下半段且 ^1.8 加速 → 布料末端甩得更多
      squash    竖向挤压，以衣摆为锚点向上压（正值=变矮变壮）
    """
    src = np.asarray(layer).astype(np.float32)
    h, w = src.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

    t = np.clip((yy - U_TOP) / max(1.0, U_HEM - U_TOP), 0.0, 1.0)
    dx = bend * np.power(1.0 - t, 1.55)

    hwt = np.clip((U_NECK - yy) / max(1.0, U_NECK - U_TOP), 0.0, 1.0)
    hwt = hwt * hwt * (3.0 - 2.0 * hwt)             # smoothstep
    dx = dx + head * hwt

    ewt = np.clip((yy - U_WAIST) / max(1.0, U_HEM - U_WAIST), 0.0, 1.0)
    dx = dx + hem * np.power(ewt, 1.8)

    xs = xx - dx
    ys = yy
    if abs(head_rot) > 1e-6:
        px, py = w * 0.5, U_NECK
        ang = math.radians(head_rot)
        ca, sa = math.cos(ang), math.sin(ang)
        rx, ry = xx - px, yy - py
        xs = xs + (rx * ca - ry * sa + px - xx) * hwt
        ys = ys + (rx * sa + ry * ca + py - yy) * hwt
    if abs(squash) > 1e-6:
        ys = U_HEM - (U_HEM - ys) * (1.0 + squash)

    out = np.clip(_grid_sample(src, xs, ys), 0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


# ---------------------------------------------------------------------------
#  腿脚：二头身只露「裙下小鞋 + 一截短腿」
# ---------------------------------------------------------------------------
def _taper(d, p0, p1, w0, w1, color, alpha):
    """锥形肢体（起点半宽 w0，终点半宽 w1）。"""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy) or 1e-6
    nx, ny = -dy / L, dx / L
    d.polygon([(p0[0] + nx * w0, p0[1] + ny * w0),
               (p1[0] + nx * w1, p1[1] + ny * w1),
               (p1[0] - nx * w1, p1[1] - ny * w1),
               (p0[0] - nx * w0, p0[1] - ny * w0)], fill=tuple(color) + (alpha,))


def _legs(img, side, pose, anim, face=1):
    """短腿 + 圆头小靴。

    二头身的关键不是「腿画得好看」，是**腿根本不该长**：大肥鱼逐行宽度剖面里
    腿只占最后 10%（0.90~1.00），是露出来的小鞋而不是两根柱子。上一版腿占 28%、
    还是两根带膝关节的柱子 —— 那是「抽象」的第三个来源。

    这里腿的上沿埋进衣摆 14px（y≈214 起），只露圆头靴 + 鞋底，读作「裙下露脚」。
    """
    SS = 3
    layer = Image.new("RGBA", (FW * SS, FH * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    la, lb, lift_a, lift_b, bob = pose
    span = 1.0 if anim == "walk" else 1.3
    foot_y = C_FOOT_Y - bob * 1.6
    cx = FW * 0.5

    specs = ((la, lift_a, -1.0), (lb, lift_b, 1.0))
    for i, (swing, lift, sgn) in enumerate(specs):
        if side:
            hx = cx - face * swing * 8.0 * span + face * sgn * 2.2
        else:
            # 原作 rel27-33 的腿脚逐行宽 10,10,9,8,7,4,2（占全宽 0.45→0.09）：
            # **两只脚几乎并在一起、越往下越窄**。之前给 ±13.0 是两条分得很开的柱子
            # （实测 rel31-32 宽 0.388 vs 原作 0.10），160px 下读作「踩高跷」。
            hx = cx + sgn * 10.0 + swing * 2.0 * sgn
        f = foot_y - lift * 5.5
        back = (i == 1)
        leg_c = C_PANTS_D if back else C_PANTS
        boot_c = (48, 53, 70) if back else C_BOOT

        x = hx * SS
        # ★ 腿的上沿必须**埋进衣摆**里。原写 `top = (f - 30.0)`：f≈232 → top=202，
        # 而衣摆 `hem = C_HEAD_TOP + C_TOTAL_H = 188` → 中间整整空 14px，
        # 实测 rel26 那一行宽度 = 0，屏幕上读作「裙子和靴子断成两截」
        # （`_v5_down.png` 下摆下方那道白缝）。改成从衣摆内侧起画。
        _hem_y = C_HEAD_TOP + C_TOTAL_H
        top = min((f - 10.0), _hem_y - 14.0) * SS
        ank = (f - 10.0) * SS
        # 原作腿很细：rel27-33 那一段每行宽度只有全宽的 0.10~0.45，两只脚加起来
        # 也才 9~10px / 22px。之前 hw_t=8.0 让每条腿 16px 宽（两只 32px），
        # 160px 下是两根柱子。收成 5.4 / 4.2。
        hw_t, hw_a = 5.4 * SS, 4.2 * SS
        _taper(d, (x, top), (x, ank), hw_t, hw_a, leg_c, 255)
        # 柱面明暗：受光侧亮带 / 背光侧暗带
        d.polygon([(x - hw_t * 0.96, top), (x - hw_t * 0.20, top),
                   (x - hw_a * 0.20, ank), (x - hw_a * 0.96, ank)],
                  fill=tuple(min(255, int(v * 1.16)) for v in leg_c) + (255,))
        d.polygon([(x + hw_t * 0.42, top), (x + hw_t, top),
                   (x + hw_a, ank), (x + hw_a * 0.42, ank)],
                  fill=tuple(int(v * 0.78) for v in leg_c) + (255,))

        # 圆头靴：鞋身 + 鞋面高光 + 鞋底
        # 原作的鞋很小（rel30-32 两脚合计只有 4~7px / 22px 全宽），不是大头皮鞋。
        hw, hh = 6.4 * SS, 5.2 * SS
        y = f * SS
        toe = sgn * 2.0 * SS
        d.ellipse((x - hw + toe, y - hh * 1.95, x + hw + toe, y + hh * 0.30),
                  fill=tuple(boot_c) + (255,))
        d.ellipse((x - hw * 0.86 + toe, y - hh * 1.78,
                   x + hw * 0.48 + toe, y - hh * 0.30),
                  fill=tuple(min(255, int(v * 1.34)) for v in boot_c) + (255,))
        d.ellipse((x - hw * 0.94 + toe, y - hh * 0.52,
                   x + hw * 0.94 + toe, y + hh * 0.30), fill=(40, 44, 60, 255))

    small = layer.resize((FW, FH), Image.LANCZOS)
    img.alpha_composite(small)


# ---------------------------------------------------------------------------
#  背视换头
# ---------------------------------------------------------------------------
def _hair_tex(bw, bh, lift=58.0, gain=0.88):
    """立绘头顶的纯发区 → 拉伸 + 抬黑，让后脑有发丝层次（不是一块黑）。"""
    src = portrait().crop((100, 18, 255, 62)).convert("RGB").resize((bw, bh), Image.LANCZOS)
    a = np.asarray(src).astype(np.float32) * gain + lift
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")
    g = np.linspace(1.06, 0.80, bh).astype(np.float32)
    m = np.clip(g * 255.0, 0, 255).astype(np.uint8)[:, None] * np.ones((1, bw), np.uint8)
    gm = Image.fromarray(m, "L")
    return ImageChops.multiply(out, Image.merge("RGB", (gm, gm, gm)))


def _place_upper(img, side, flip, bob):
    """把 chibi 上身贴进帧，返回实际落下的 alpha 遮罩。

    侧视不能旋转（试过 2.6°，读起来是「整个人在倾倒」而不是「身体转到侧面」），
    改用三件事：① 横向压缩 0.70 ② 远侧压暗 0.88 ③ 压缩后中轴跟着换算。
    """
    u = tone(upper())
    axis = FW * 0.5
    if side:
        w = max(1, int(round(u.size[0] * 0.70)))
        u = u.resize((w, u.size[1]), Image.LANCZOS)
        axis *= 0.70
    if flip:
        u = u.transpose(Image.FLIP_LEFT_RIGHT)
        axis = u.size[0] - axis
    x = int(round(FW * 0.5 - axis))
    y = int(round(bob * 1.6))
    img.alpha_composite(u, (x, y))
    m = Image.new("L", (FW, FH), 0)
    m.paste(u.split()[3], (x, y))
    return m


def _face_mask(img, y_head_top):
    """把脸从「肤色像素」长成一个实心块，返回 (mask L 图, bbox)。

    为什么要「长实心」而不是只在肤色像素上重画：写实五官（眼睛、眉毛、鼻梁阴影）
    **不是肤色**，只覆盖肤色的话它们会原样留在新脸上面。

    做法：逐行取肤色像素的 min..max 横向跨度（一趟就把同行的眼睛/眉毛吞掉），
    再逐列补上下两段之间的空隙；最后 Max/Min 滤波磨圆 + 轻微高斯让边缘服帖。
    """
    a = np.asarray(img).astype(np.int32)
    al, r, g, b = a[:, :, 3], a[:, :, 0], a[:, :, 1], a[:, :, 2]
    skin = (al > 90) & (r > 138) & (r - b > 16) & (r - g > 5) & (g > b)

    # 只在「头部」这一段找脸：下巴以下（脖子、颈侧、衣领附近的暖色）一律不算，
    # 否则脸块会顺着脖子一路拉到衣领，读起来像一张长条面具。
    y0 = max(0, int(y_head_top) + 6)
    y1 = min(FH, int(C_NECK_Y) + 1)
    # 行内只取**包含头中轴的那一段**连续肤色。立绘两侧鬓发里也有被照亮的暖色，
    # 取 min..max 会把它们一起吞进来，脸就横跨整个头。
    hbb = head_box()
    cx_head = (hbb[0] + hbb[2]) * 0.5

    sub = np.zeros((FH, FW), bool)
    for yy in range(y0, y1):
        idx = np.nonzero(skin[yy])[0]
        if len(idx) < 5:
            continue
        segs, s, prev = [], idx[0], idx[0]
        for v in idx[1:]:
            if v - prev > 4:
                segs.append((int(s), int(prev)))
                s = v
            prev = v
        segs.append((int(s), int(prev)))
        segs = [t for t in segs if t[1] - t[0] >= 8]
        if not segs:
            continue
        near = min(segs, key=lambda t: 0.0 if t[0] <= cx_head <= t[1]
                   else min(abs(t[0] - cx_head), abs(t[1] - cx_head)))
        sub[yy, near[0]:near[1] + 1] = True
    if not sub.any():
        return None, None
    for xx in range(FW):            # 列方向补洞
        col = np.nonzero(sub[:, xx])[0]
        if len(col) > 1:
            sub[col[0]:col[-1] + 1, xx] = True

    full = np.zeros((FH, FW), np.uint8)
    full[y0:y1] = np.where(sub[y0:y1], 255, 0).astype(np.uint8)
    m = Image.fromarray(full, "L")
    m = m.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))
    bb = m.getbbox()
    if bb is None:
        return None, None

    # 裁成**椭圆**脸。逐行 min..max 得到的是「上宽下宽的方脸」，上沿是一条直线，
    # 在深色头发上会读成「脸上贴了一块浅色牌子」。Q 版脸是圆的：用 bbox 内切椭圆
    # 乘一道遮罩，上沿收成弧形，刘海压上去就自然了。
    x0, yy0, x1, yy1 = bb
    ell = Image.new("L", (FW, FH), 0)
    ImageDraw.Draw(ell).ellipse(
        [x0 - 1, yy0 - 1, x1, yy1 + int((yy1 - yy0) * 0.06)], fill=255)
    m = ImageChops.multiply(m, ell)

    # ★ 直接**重建**成一个干净椭圆，而不是把不规则的旧 mask 缩窄。
    # 缩窄不规则 mask 会把边缘的锯齿一起带过来（`_dbg_nface2_down.png` 左侧那排台阶）。
    # 脸宽 = 头宽的 `C_FACE_W_RATIO`（0.55，大肥鱼实测值）—— 立绘原本 0.65，
    # 因为头段是整体统一倍率放大的，脸跟着一起被放大，看着像「成年人的脸贴在帽子上」。
    #
    # ★★ 脸高也必须压：源图脸行 63..139 直接映射过来占头高的 **72%**，
    # 而且上沿紧贴发顶下方 28px —— 结果脸和头几乎一样高（实测脸 97×101、头高 99），
    # 读作「一张面具嵌进发团」。Q 版的脸只占头的下半部分，上面要留给头发。
    # `C_FACE_H_RATIO` = 脸高 ÷ 头高，下巴锁在 `C_NECK_Y`（不变），顶部往上推。
    fx_mid = (x0 + x1) * 0.5
    # 下巴锁在 `C_NECK_Y`（头底），**不要用 `yy1`** —— 源图脸行 63..139 映射后
    # 底沿会落到比头底还低 9px 的位置，脸就顺着脖子淌下去（实测 bb 下沿 153 > 头底 144）。
    fy_bot = float(min(yy1, C_NECK_Y))
    fy_top = fy_bot - C_HEAD_H * C_FACE_H_RATIO
    if fy_top >= fy_bot - 6:
        fy_top = fy_bot - max(6.0, C_HEAD_H * 0.30)
    fw_want = C_HEAD_HW * 2.0 * C_FACE_W_RATIO
    fh_want = fy_bot - fy_top
    m = Image.new("L", (FW, FH), 0)
    ImageDraw.Draw(m).ellipse(
        [fx_mid - fw_want * 0.5, fy_top,
         fx_mid + fw_want * 0.5, fy_bot + fh_want * 0.06], fill=255)

    # 「要抹掉的旧脸」用同一组纵向范围（旧脸的高宽都比新脸大），横向再各外扩几像素。
    cover = Image.new("L", (FW, FH), 0)
    ImageDraw.Draw(cover).ellipse(
        [fx_mid - fw_want * 0.5 - 6, fy_top - 3,
         fx_mid + fw_want * 0.5 + 6, fy_bot + fh_want * 0.06], fill=255)
    cover = cover.filter(ImageFilter.GaussianBlur(0.9))

    m = m.filter(ImageFilter.GaussianBlur(0.9))
    bb = m.getbbox()
    if bb is None:
        return None, None, None
    return m, bb, cover
    bb = m.getbbox()
    if bb is None:
        return None, None
    return m, bb


def _paint_face(w, h, side=False):
    """在 4× 画布上画 Q 版五官，返回 RGBA (w, h)。坐标全部按 w/h 归一化。"""
    S = FACE_SS
    W, H = max(8, int(w * S)), max(8, int(h * S))
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx = W * 0.5
    if side:                        # 侧视：整张脸朝「前方」偏一点，读作转过去了
        cx = W * (0.56 if True else 0.5)

    # ★ 眼睛尺寸按原作反推。原作脸只有 5 行高（rel08-12）、眼睛是 1~2px 的暗色短横，
    # 换算到本帧脸高 ~44px 时眼睛约 8~9px 宽。前几版 `eye_hw = W*0.104`（≈13px）
    # 配 `eye_hh = H*0.205`（≈9px 高）—— 在 160px 屏幕上是两只占了半张脸的巨眼，
    # 读作「美少女」而不是原作那个眉眼细长的少年。收到 0.082 / 0.150。
    eye_cy = H * 0.545
    eye_hw = W * 0.082
    eye_hh = H * 0.150
    eye_dx = W * 0.188

    for sgn in (-1, +1):
        ex = cx + sgn * eye_dx

        # 虹膜：下亮上暗 + 深瞳 + 两处高光，这是「Q 版大眼睛」读出来的关键
        d.ellipse([ex - eye_hw, eye_cy - eye_hh, ex + eye_hw, eye_cy + eye_hh],
                  fill=C_EYE_IRIS_B)
        d.ellipse([ex - eye_hw * 0.94, eye_cy - eye_hh * 0.96,
                   ex + eye_hw * 0.94, eye_cy + eye_hh * 0.30], fill=C_EYE_IRIS_T)
        d.ellipse([ex - eye_hw * 0.44, eye_cy - eye_hh * 0.42,
                   ex + eye_hw * 0.44, eye_cy + eye_hh * 0.56], fill=C_EYE_PUPIL)
        hr = eye_hw * 0.34
        d.ellipse([ex - eye_hw * 0.30 - hr, eye_cy - eye_hh * 0.34 - hr,
                   ex - eye_hw * 0.30 + hr, eye_cy - eye_hh * 0.34 + hr],
                  fill=(255, 255, 255, 255))
        hr2 = eye_hw * 0.16
        d.ellipse([ex + eye_hw * 0.46 - hr2, eye_cy + eye_hh * 0.34 - hr2,
                   ex + eye_hw * 0.46 + hr2, eye_cy + eye_hh * 0.34 + hr2],
                  fill=(255, 255, 255, 165))

        # 上眼线（比虹膜宽一圈的弧，压住虹膜上缘）
        lw = max(1, int(eye_hw * 0.40))
        d.arc([ex - eye_hw * 1.10, eye_cy - eye_hh * 1.12,
               ex + eye_hw * 1.10, eye_cy + eye_hh * 1.00],
              185, 356, fill=C_EYE_LASH, width=lw)
        # 外眼角挑一笔
        ox = ex + sgn * eye_hw * 0.98
        d.line([(ox, eye_cy - eye_hh * 0.52), (ox + sgn * eye_hw * 0.30, eye_cy - eye_hh * 0.92)],
               fill=C_EYE_LASH, width=max(1, int(eye_hw * 0.26)))

        # 眉毛：比眼短、比眼细，位置贴着眼（Q 版眉毛离眼睛近）
        bw = max(1, int(eye_hw * 0.22))
        d.arc([ex - eye_hw * 1.02, eye_cy - eye_hh * 1.90,
               ex + eye_hw * 1.02, eye_cy - eye_hh * 0.62],
              200, 340, fill=C_BROW, width=bw)

    # 鼻子：只有一个点（写实鼻梁是最大的「不像 Q 版」来源）
    nd = max(1.6, W * 0.016)
    d.ellipse([cx - nd, H * 0.795 - nd, cx + nd, H * 0.795 + nd], fill=C_FACE_LINE)

    # 嘴：一条向下弯的小弧
    mw, mh = W * 0.062, H * 0.052
    d.arc([cx - mw, H * 0.862 - mh, cx + mw, H * 0.862 + mh],
          18, 162, fill=C_MOUTH, width=max(1, int(W * 0.020)))

    # 腮红：单独一层高斯，避免边缘硬
    bl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bl)
    for sgn in (-1, +1):
        bx = cx + sgn * W * 0.335
        by = H * 0.735
        rw, rh = W * 0.115, H * 0.072
        bd.ellipse([bx - rw, by - rh, bx + rw, by + rh], fill=C_BLUSH + (120,))
    bl = bl.filter(ImageFilter.GaussianBlur(max(1.0, W * 0.020)))
    im.alpha_composite(bl)

    return im.resize((max(1, int(w)), max(1, int(h))), Image.LANCZOS)


def _chibi_face(img, y_head_top, side=False, hair_msk=None):
    """把 `img` 上的写实脸换成 Q 版脸（原地改 img 的副本并返回）。

    `hair_msk` = `_back_hair()` 那团发量的 alpha（L 图）。用来把「旧脸的边缘」
    挖透，露出下面真正的头发 —— 详见函数末尾那段注释。
    """
    m, bb, cover = _face_mask(img, y_head_top)
    if m is None:
        return img
    x0, yy0, x1, yy1 = bb
    fw, fh = x1 - x0, yy1 - yy0
    if fw < 12 or fh < 12:
        return img

    # 抹平：整块填竖向渐变肤色（上亮下暖）。
    #
    # ★ 用**收窄后的新脸 mask `m`**，不是 `cover`。`cover` 是收窄前的整块旧脸
    # （含耳朵/鬓角，实测 bbox 123px 宽），拿它填肤色等于把脸又撑回 0.75 头宽 ——
    # 这是「脸太大」的最后一个来源。旧脸多出来的那一圈交给函数末尾的「挖透」
    # 处理（清 alpha 露出下面的真头发），这里只保证新脸本身干净。
    fb = m.getbbox() or (x0, yy0, x1, yy1)
    fx0_, fy0_, fx1_, fy1_ = fb
    cw2, ch2 = fx1_ - fx0_, fy1_ - fy0_
    grad = np.zeros((ch2, cw2, 4), np.float32)
    for i in range(ch2):
        t = i / max(1.0, ch2 - 1.0)
        grad[i, :, 0] = C_FACE_TOP[0] + (C_FACE_BOT[0] - C_FACE_TOP[0]) * t
        grad[i, :, 1] = C_FACE_TOP[1] + (C_FACE_BOT[1] - C_FACE_TOP[1]) * t
        grad[i, :, 2] = C_FACE_TOP[2] + (C_FACE_BOT[2] - C_FACE_TOP[2]) * t
        grad[i, :, 3] = 255.0
    sub_c = np.asarray(m.crop(fb)).astype(np.float32) / 255.0
    grad[:, :, 3] *= sub_c
    face = Image.fromarray(np.clip(grad, 0, 255).astype(np.uint8), "RGBA")

    out = img.copy()
    out.alpha_composite(face, (fx0_, fy0_))

    # 五官：只画在脸的上 3/4，避免贴到脖子
    fx0, fx1 = x0 + int(fw * 0.04), x1 - int(fw * 0.04)
    fy0, fy1 = yy0, yy0 + int(fh * 0.86)
    fw2, fh2 = max(8, fx1 - fx0), max(8, fy1 - fy0)
    feats = _paint_face(fw2, fh2, side=side)
    out.alpha_composite(feats, (fx0, fy0))

    # 下巴/脖子交界一道淡影，别让脸和脖子糊成一片
    sh = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.rectangle([x0, yy0 + int(fh * 0.88), x1, yy0 + int(fh * 0.96)],
                 fill=C_FACE_SHADE + (90,))
    sh = sh.filter(ImageFilter.GaussianBlur(1.6))
    sm = np.asarray(sh).astype(np.float32)
    sm[:, :, 3] *= np.asarray(m).astype(np.float32) / 255.0
    out.alpha_composite(Image.fromarray(np.clip(sm, 0, 255).astype(np.uint8), "RGBA"))

    # ★ 把「旧脸的边缘」**挖透**，让下面那团真头发露出来。
    #
    # 换小的 Q 版脸之后，旧脸的边缘（含耳朵、耳侧、鬓角内侧的肤色）仍留在原处，
    # 在新脸两侧露一圈棕色 —— 之前两次尝试都不对：
    #   ① 从头框里找肤色刷成发色 → 头发里的暖棕高光也被刷平，整块头发变死黑；
    #   ② 只刷贴着脸的一圈环带 → 环带里的肤色被刷成近黑，脸周围出现一圈黑箍
    #      （`_dbg_ear2_down.png`，比原问题更难看）。
    # 正确做法：旧脸范围减去新脸 = 一圈「该是头发」的区域，把这里的 alpha 清零。
    # 下面本来就垫着 `_back_hair` 那团真发量（含高光与纹理），清掉就自然接上，
    # 不需要凭空指定颜色。只有发团覆盖不到的地方（脖子两侧）才退回填发色。
    if hair_msk is not None:
        arr = np.asarray(out).astype(np.float32)
        hm = np.asarray(hair_msk).astype(np.float32) / 255.0
        ring = np.asarray(cover).astype(np.float32) / 255.0
        keep = np.asarray(m).astype(np.float32) / 255.0
        hole = np.clip(ring - keep, 0.0, 1.0)
        arr[:, :, 3] *= (1.0 - hole * np.clip(hm * 3.0, 0.0, 1.0))
        out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")

    # ★ 刘海：压在额头上的发帘，让脸只露下半张。
    #
    # 没有刘海时，脸是一整块从发际线到下巴的大椭圆，160px 下读作「一张面具
    # 嵌在一个圆球里」。大肥鱼的脸之所以显小，是因为**额头被头发盖住了** ——
    # 眼睛以上的面积全算头发，脸只露出眼周围的 2/3。
    out = _paint_bangs(out, m, x0, yy0, x1, yy1, hair_msk=hair_msk)
    return out


def _paint_bangs(img, face_mask, x0, yy0, x1, yy1, hair_msk=None):
    """在脸的上沿画一排发帘（中分 + 两侧鬓发），returns 新图。

    `face_mask` 是新脸的范围；`hair_msk` 是发团轮廓。
    ★ 发帘**必须从头顶一路铺下来**，上边界取 `C_HEAD_TOP`（不是脸的上沿）：
    脸被压到 62% 头高之后，脸顶上方空出一条「原本是额头」的区域，那里既没有
    新脸覆盖、头发 mask 又只在两侧，于是露出立绘原来的皮肤 —— 屏幕上读作
    「额头上一块秃斑 + 一条黑带」。让它从头顶铺下来就没有这条缝了。
    """
    SS = 3
    W, H = FW * SS, FH * SS
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    cx = FW * 0.5
    fw = float(x1 - x0)
    fh = float(yy1 - yy0)
    # 发帘下沿：脸顶往下 24%
    #
    # ★ 这个百分比直接决定「有没有额头」：给 0.34 时发帘下沿落在 y≈95，
    # 而眼睛顶就在 y≈93 —— 额头一点不剩，160px 下整张脸读作「从头盔的缝里露出来」
    # （`_chk_head8.png`）。0.24 让发帘停在眉心上方，留出一小截额头。
    base_y = yy0 + fh * 0.24
    span = fw * 0.62
    top_y = C_HEAD_TOP - 2.0
    pts = []
    n = 48
    for i in range(n + 1):
        u = i / n
        xx = cx - span + 2.0 * span * u
        # 下沿形状 = 中间平（中分那条缝）+ 两侧各两个小尖 + 越靠边越低（盖太阳穴）。
        # 注意**中间不能起尖**：起尖就成了心形刘海（`_dbg_b30_down.png`）。
        dd = abs(u - 0.5) * 2.0
        y = base_y + fh * 0.13 * (dd ** 1.7)
        y -= fh * 0.045 * abs(math.sin(dd * math.pi * 2.0))
        pts.append((xx * SS, y * SS))
    poly = [((cx - span) * SS, top_y * SS)] + pts + \
           [((cx + span) * SS, top_y * SS)]
    # ★ 发帘不能是一块**纯色平板**。
    # 之前直接 `d.polygon(poly, fill=C_HAIR + (255,))` → 实机 160px 下读作
    # 「戴了一顶黑色方块帽」（`_sh_player4x.png`）：因为这块平板把底层
    # `_recolor_hair` 那套「圆形轮廓 + 左上高光」的 cel 明暗整块盖掉了，
    # 头发从「有体积的一团」退化成「一个色块」。
    # 这里改成解析渐变重新给发帘上明暗（不用腐蚀滤镜 —— SS 画布上 5 次
    # MinFilter 会让出表时间多出十几秒，而屏幕上只有 160px，平滑渐变已足够）。
    shape = Image.new("L", (W, H), 0)
    ImageDraw.Draw(shape).polygon(poly, fill=255)
    xs_ = np.arange(W, dtype=np.float32)[None, :] / SS
    ys_ = np.arange(H, dtype=np.float32)[:, None] / SS
    u_ = np.clip((xs_ - (cx - span)) / max(1.0, 2.0 * span), 0.0, 1.0)
    v_ = np.clip((ys_ - top_y) / max(1.0, (base_y + fh * 0.16) - top_y), 0.0, 1.0)
    # 光从左上来：越靠上、越靠左越亮；越靠下越暗
    L_ = np.clip(0.50 + 0.42 * (1.0 - v_) + 0.16 * (1.0 - u_), 0.0, 1.0)
    c_d = np.array(C_HAIR_D, np.float32)
    c_b = np.array(C_HAIR, np.float32)
    c_l = np.array(C_HAIR_L, np.float32)
    lo = np.clip(L_ / 0.58, 0.0, 1.0)
    hi = np.clip((L_ - 0.58) / 0.42, 0.0, 1.0)
    shade = c_d + (c_b - c_d) * lo[..., None]
    shade = shade + (c_l - shade) * (hi[..., None] * 0.55)
    # 下沿压暗：让发帘与脸颊之间有分界（否则仍读成一块平板）
    edge = np.clip((v_ - 0.80) / 0.20, 0.0, 1.0)[..., None] * 0.35
    shade = shade * (1.0 - edge) + c_d * edge
    rgba = np.concatenate(
        [shade, np.asarray(shape).astype(np.float32)[..., None]], axis=2
    )
    lay = Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8), "RGBA")

    # ★ 中分：**一条柔和的中央阴影**，靠大半径高斯做出来。
    # 试过两种都不行：① 挖透明洞 → 露出下层的中央高光 = 一条从发顶贯到眉心的光柱
    # （「独角兽的角」）；② 硬边多边形压暗 → 读作「一根垂下来的黑楔子」。
    # 分缝只该是「这里凹进去一点」，不该有轮廓。
    seam = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(seam)
    sd.line([(cx * SS, (top_y + 2.0) * SS), (cx * SS, (base_y - fh * 0.04) * SS)],
            fill=170, width=max(1, int(fw * 0.055 * SS)))
    seam = seam.filter(ImageFilter.GaussianBlur(2.4 * SS))
    sm_ = np.asarray(seam).astype(np.float32) / 255.0
    d = ImageDraw.Draw(lay)

    # 发顶偏左的高光：**扁而宽**地贴着发顶弧线走。
    # ⚠ 不能做成竖长椭圆 —— 那会变成一条从发顶贯到眉心的亮条（读作光柱）。
    hl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hl)
    hd.ellipse([(cx - span * 0.96) * SS, (top_y + 1.0) * SS,
                (cx + span * 0.22) * SS, (top_y + fh * 0.11) * SS],
               fill=C_HAIR_L + (88,))
    hl = hl.filter(ImageFilter.GaussianBlur(2.4 * SS))
    lay.alpha_composite(hl)
    # 高光会盖淡分缝 → 合成完再压一次中央阴影（跟上面同一套高斯）
    arr_b = np.asarray(lay).astype(np.float32)
    for c3 in range(3):
        arr_b[:, :, c3] = arr_b[:, :, c3] * (1.0 - sm_ * 0.50) + C_HAIR_D[c3] * (sm_ * 0.50)
    lay = Image.fromarray(np.clip(arr_b, 0, 255).astype(np.uint8), "RGBA")
    lay = lay.filter(ImageFilter.GaussianBlur(0.45 * SS))
    mm = np.asarray(lay).astype(np.float32)
    # lay 是 SS 倍画布，两张 mask 都是帧分辨率 → 先放大
    fm_img = face_mask.resize((W, H), Image.LANCZOS) if face_mask.size != (W, H) else face_mask
    fm = np.asarray(fm_img).astype(np.float32) / 255.0
    if hair_msk is not None:
        hm_img = hair_msk.resize((W, H), Image.LANCZOS) if hair_msk.size != (W, H) else hair_msk
        hmm = np.asarray(hm_img).astype(np.float32) / 255.0
        # 头顶以上没有发团也不该画；发团轮廓内一律允许
        mm[:, :, 3] *= np.clip(np.maximum(fm * 1.35, hmm), 0.0, 1.0)
    else:
        gr_img = fm_img.filter(ImageFilter.MaxFilter(3 * SS))
        grow = np.asarray(gr_img).astype(np.float32) / 255.0
        mm[:, :, 3] *= np.clip(fm + grow * 0.55, 0.0, 1.0)
    mm = np.asarray(Image.fromarray(np.clip(mm, 0, 255).astype(np.uint8), "RGBA")
                    .resize((FW, FH), Image.LANCZOS)).astype(np.float32)
    out = img.copy()
    out.alpha_composite(Image.fromarray(np.clip(mm, 0, 255).astype(np.uint8), "RGBA"))
    return out


def _back_hair(img, side=False, flip=False):
    """在 `img` 上画一团垫底的头发，返回 `(img, mask)`。

    `mask` 是发团的 alpha 轮廓，调用方拿它去**裁立绘的头发** —— 这一步是整条
    思路的要害：不裁的话，立绘自己那条破碎的发丝边界仍然露在发团外面，等于
    两套轮廓在抢（`_dbg_hair_down.png` 就是这样：发团是斗篷、立绘是扇贝边）。
    裁过之后外形由发团独家决定，立绘只贡献团**内部**的纹理。

    形状按大肥鱼的逐行宽度剖面反推：颅侧最宽（占满头顶两侧）→ 到肩收窄一点 →
    再往下散开成垂到胸前的两束长发，末端收圆。侧视时整体横向压 0.86、往背后偏。
    """
    S = HAIR_SS
    W, H = FW * S, FH * S
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)

    # 发顶必须收成尖：`hw_top` 是**第一行**的宽度，给 0.70 会让头顶出现一条
    # 57px 宽的水平平台 + 两个直角拐角（`_dbg_bun5_down.png` 顶部那块「桌板」）。
    # ★ 给 0（不是 0.26）：`_hair_hw` 的四分之一圆本身就从 0 宽起步，已经是圆顶；
    # 再留 42px 的平头、上面又叠一个半圆盖，两者合起来就是「锅盖提手」的真身。
    # 半圆盖**已彻底删除** —— 叠了会在颅顶正中顶出小凸起，还把发顶推出帧（fill→99%）。
    # ★ 发顶不能收成尖（`hw_top=0`）：那样颅顶是一个锥尖，发髻只能架在锥尖上，
    # 中间细成一根「杆」，读作「棒棒糖」（`_chk_bun_down.png` 三向都是）。
    # 给 0.30 让颅顶是一个 49px 宽的圆肩，发髻正好坐在这个肩上。
    # （早期 0.26 会变「桌板」是**另外**的原因：当时还额外叠了一个半圆盖，
    #   平台 + 盖子合起来才是那块板。现在没有盖子了，圆弧本身足够圆。）
    hw_top = C_HEAD_HW * 0.43       # 颅顶宽度（原作 rel00 全宽 6/22 = 27%，换算 ≈0.43×头半宽）
    # ★ 原作的头（含发）剪影：rel00-05 从 6px 涨到 13px（发团最宽），rel06-13
    # **一路收到 10px 再收到 9px**，而同一段的**脸只有 4~6px 宽** ——
    # 即「发团只在头顶最宽，到腮边几乎收光，只剩两道细鬓发」。
    # 之前 `hw_low = 0.84`（几乎不收）让头发从顶点到下巴保持同一宽度、
    # 且宽过脸一大圈 → 160px 下是**给脸套了个黑头套**，这是「不像」最刺眼的一处。
    hw_mid = C_HEAD_HW * 0.72       # 颅侧最宽（像素面积口径：头发应占总面积 ~25%）
    hw_low = C_HEAD_HW * 0.46       # 腮边收光（脸半宽 0.44，只剩一丝鬓发）
    cy = C_HEAD_TOP
    chin = C_NECK_Y
    # ★ 垂发末端**不能低过下巴太多**。原作里「头（含发）」只占全身 14/33 = 42%，
    # 头发在下巴附近就收住了；给 `C_HEAD_H*0.30`（垂到 y=138，下巴 112 下方 26px）
    # 时，头发把整个上身盖住，实测头含发占全高 58%，读作「大头娃娃拖着一条黑裙」。
    # 收到 +0.06 后发梢刚过下巴 5px，正是原作那一圈鬓发。
    tip = C_NECK_Y + C_HEAD_H * 0.02

    cx = FW * 0.5 * S
    if side:
        cx += (0.06 * FW) * S if not flip else (-0.06 * FW) * S

    def px(v):
        return v * S

    # 逐行宽度：`_hair_hw` 给剖面（顶部是四分之一圆，不是 sin 缓动 —— 见该函数注释）
    rows = int(px(tip - cy))
    for i in range(rows):
        t = i / max(1.0, rows - 1.0)
        y = cy + (tip - cy) * t
        hw = _hair_hw(t, hw_top, hw_mid, hw_low)
        if side:
            hw *= 0.86
        d.line([(cx - px(hw), px(y)), (cx + px(hw), px(y))],
               fill=C_HAIR, width=max(1, S + 1))

    # 顶端不再叠半圆盖：`_hair_hw` 的四分之一圆本身就是圆顶，见 `hw_top` 注释。

    # 侧发：两束从太阳穴垂下、贴着脸颊的短发。
    #
    # ★ 以前给 `lock_bottom = tip + C_HEAD_H*0.28`（垂到 y≈142），在下巴（112）下方
    # 又挂了 30px 黑发，把肩颈整个盖住 —— 屏幕上读作「黑色长裙从头上罩下来」，
    # 与原作（鬓发只到下巴、肩是青蓝袍）完全不像。原作里鬓发只延伸到头底往下
    # 一小截，肩线是干净的。这里让鬓发止于下巴下方 6px。
    lock_bottom = chin + C_HEAD_H * 0.03
    for sgn in (-1, 1):
        ly0 = cy + (tip - cy) * 0.42
        n_lock = int(px(lock_bottom - ly0))
        for j in range(n_lock):
            u = j / max(1.0, n_lock - 1.0)
            yy = ly0 + (lock_bottom - ly0) * u
            w = px(hw_mid * (0.115 + 0.055 * math.sin(u * math.pi))) * (1.0 - 0.55 * u ** 2.2)
            xc2 = cx + sgn * px(hw_mid * (0.60 + 0.07 * u))
            if side:
                xc2 = cx + sgn * px(hw_mid * (0.46 + 0.05 * u))
            d.line([(xc2 - w, px(yy)), (xc2 + w, px(yy))],
                   fill=C_HAIR, width=max(1, S))

    # 发髻做成**这团头发往上鼓出的一块**，不是另画一颗球放在头顶。
    #
    # 单独画球会在球与颅顶之间留一道缝，读作「头上顶了个碗」（`_dbg_bun3_down.png`）。
    # 形状并进同一团发量后，外形是一条连续的轮廓，发髻就是头发本身鼓起来的部分 ——
    # 大肥鱼的呆毛/发团也是这么处理的。
    #
    # （早期版本画过「丸子 + 银箍」的组合，五种位置全失败：烟囱/天线、顶碗、
    #   锅盖提手、帽檐、提手环 —— 详见 `_chk_head8.png`、`_chk_bun*_down.png`。
    #   根因是原作**正面根本没有球**，任何球都会读成异物。）
    # ★★ 头顶**没有**突出的发髻球 —— 这是本轮量出来的硬事实。
    #
    # 原作 down 帧逐行 span（bbox 20×31）：rel00 w=4 → rel01 w=6 → rel02 w=8 →
    # rel05-06 w=12（最宽）→ 一路收到 rel12 w=2。**最上面那行只有 4px**，
    # 就是一颗圆头的顶点，中间没有任何「细脖子 + 球」的结构。
    # 之前画了一颗半径 0.26 头半宽的发髻球、球心只压进颅顶 10%，结果球与颅顶之间
    # 留出细颈，160px 下读作**头顶装了一个提手**（`_vE_real4x.png` 顶部那个环）。
    # 原作那只角色的「高马尾」在**侧视/背视**里才看得到（left/right/up 帧的
    # rel00-07 都宽到 12~15px 并且向后甩），正面的发髻是**藏在轮廓里**的。
    #
    # 所以：不画球，只在**发团圆顶自己的顶部**压一条浅青白亮带（见下）。
    # 这条亮带是原作 rel00-01 那两行（宽 4/6 = 该行头宽的大部分，色 #EAFAFD/#ADD0D6），
    # 160px 屏幕上其余全是深发 + 蓝袍，只有它能第一眼认出原主角。
    # 画法：宽过轮廓的矩形，由下面那步 mask 自动裁成「头顶的一个亮盖」。
    _band_top = C_HEAD_TOP
    _band_h = max(4.0, (tip - C_HEAD_TOP) * 0.135)
    d.rectangle([px(cx / S - C_HEAD_HW * 0.80), px(_band_top),
                 px(cx / S + C_HEAD_HW * 0.80), px(_band_top + _band_h)],
                fill=C_BUN_BAND)
    # 上缘一道更亮的压边，让亮带不是一块平色板
    d.rectangle([px(cx / S - C_HEAD_HW * 0.80), px(_band_top),
                 px(cx / S + C_HEAD_HW * 0.80),
                 px(_band_top + max(1.6, _band_h * 0.40))],
                fill=C_BUN_BAND_L)
    # 亮带下缘一道暗边：让它是「绕过去的一条带」，不是头顶被削平
    d.line([(px(cx / S - C_HEAD_HW * 0.80), px(_band_top + _band_h)),
            (px(cx / S + C_HEAD_HW * 0.80), px(_band_top + _band_h))],
           fill=C_HAIR_D + (170,), width=max(1, int(1.2 * S)))
    # 头顶圆球感：一道柔和高光压在亮带下方（`bun_*` 已随发髻球一起删除）
    bh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(bh).ellipse(
        [px(cx / S - hw_mid * 0.62), px(cy + (tip - cy) * 0.10),
         px(cx / S + hw_mid * 0.10), px(cy + (tip - cy) * 0.34)],
        fill=C_HAIR_L + (120,))
    bh = bh.filter(ImageFilter.GaussianBlur(px(1.6)))
    lay.alpha_composite(bh)

    # 高光带 + 暗部：靠左受光、右下压暗，做出球体感
    band = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(band)
    bx = cx - px(hw_mid * 0.34)
    bd.ellipse([bx - px(hw_mid * 0.52), px(cy + hw_top * 0.30),
                bx + px(hw_mid * 0.52), px(tip - C_HEAD_H * 0.20)],
               fill=C_HAIR_L + (150,))
    band = band.filter(ImageFilter.GaussianBlur(px(6.0)))
    lay.alpha_composite(band)

    dark = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dark)
    dd.ellipse([cx + px(hw_mid * 0.10), px(cy + hw_top * 0.55),
                cx + px(hw_mid * 1.55), px(tip + C_HEAD_H * 0.10)],
               fill=C_HAIR_D + (170,))
    dark = dark.filter(ImageFilter.GaussianBlur(px(5.0)))
    lay.alpha_composite(dark)

    # 发丝分缕：两三条同色系、只差一点亮度的极细线，引导视线。
    # 没有分缕时头发是一整块均匀深色椭圆，读作「戴了个头盔」。
    # ★ 必须极细极淡（屏幕上 0.5~0.7px）—— 粗了或亮了读成「刻在头盔上的划痕」
    # （`_dbg_b9_down.png`）。层序：一定要在 `dark` 之后画，否则被暗部整片盖住。
    # ★ 每条分缕都**止于下巴以上**（`f1 <= 0.72`）：到肩会把整团头发切成竖条，
    # 160px 下读作「一排排骨」。宁可短、宁可淡。
    pull = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pull)
    for sgn in (-1, 1):
        for k in range(2):
            f0 = 0.26 + k * 0.18
            f1 = 0.58 + k * 0.14
            x0 = cx + sgn * px(hw_mid * (0.26 + k * 0.22))
            y0 = cy + (tip - cy) * f0
            x1 = cx + sgn * px(hw_mid * (0.44 + k * 0.18))
            y1 = cy + (tip - cy) * f1
            xc = cx + sgn * px(hw_mid * (0.20 + k * 0.28))
            yc = cy + (tip - cy) * (f0 + (f1 - f0) * 0.55)
            pd.line([(x0, y0), (xc, yc), (x1, y1)],
                    fill=C_HAIR_L + (72,),
                    width=max(1, int((1.5 - k * 0.20) * S)),
                    joint="curve")
    pull = pull.filter(ImageFilter.GaussianBlur(px(0.7)))
    lay.alpha_composite(pull)

    # 只保留「发团轮廓内」的像素，别让高斯外溢成雾
    msk = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(msk)
    # 侧发也要进 mask，否则被下面那步「只留轮廓内像素」削掉
    for sgn in (-1, 1):
        ly0 = cy + (tip - cy) * 0.46
        n_lock = int(px(lock_bottom - ly0))
        for j in range(n_lock):
            u = j / max(1.0, n_lock - 1.0)
            yy = ly0 + (lock_bottom - ly0) * u
            w = px(hw_mid * (0.115 + 0.055 * math.sin(u * math.pi))) * (1.0 - 0.55 * u ** 2.2)
            xc2 = cx + sgn * px(hw_mid * (0.60 + 0.07 * u))
            if side:
                xc2 = cx + sgn * px(hw_mid * (0.46 + 0.05 * u))
            md.line([(xc2 - w, px(yy)), (xc2 + w, px(yy))],
                    fill=255, width=max(1, S))
    for i in range(rows):
        t = i / max(1.0, rows - 1.0)
        y = cy + (tip - cy) * t
        hw = _hair_hw(t, hw_top, hw_mid, hw_low)
        if side:
            hw *= 0.86
        md.line([(cx - px(hw), px(y)), (cx + px(hw), px(y))],
                fill=255, width=max(1, S + 1))
    # 发髻球已删除（正面没有球），mask 里也就不再需要那两块 ellipse。
    msk = msk.filter(ImageFilter.GaussianBlur(px(0.8)))
    a = np.asarray(lay).astype(np.float32)
    a[:, :, 3] *= np.asarray(msk).astype(np.float32) / 255.0
    lay = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")

    lay = lay.resize((FW, FH), Image.LANCZOS)
    out = img.copy()
    out.alpha_composite(lay)
    return out, lay.split()[3]


def _hair_hw(t, hw_top, hw_mid, hw_low):
    """发团的逐行半宽（t: 0=发顶，1=垂发末端）。

    ★ 顶部必须用**四分之一圆**（`sqrt(2u-u²)`）而不是 sin 缓动。
    sin 缓动从 `hw_top` 起步，第一行就已经 57px 宽 → 头顶出现一条水平平台 +
    两个直角拐角，读作「桌板」（`_dbg_bun5_down.png`）。圆函数从 0 起步、斜率无穷大，
    是真正的圆顶：`hw = hw_mid*sqrt(1-(1-u)²)`。
    `hw_top` 只在 `t=0` 时用来给圆顶留一个极小的平头（配合描边看得出圆润），
    实际宽度由圆弧决定。
    """
    if t < 0.34:
        # ★ 圆顶但**必须收尖**：原作 rel00 只有 4/20 宽（最宽 12），
        #   是从下往上收的锥体 + 顶部一个小髻，不是半球。
        #   用四分之一圆（从 0 起步、斜率无穷）画出来是一个「宽圆的蘑菇盖」。
        #   这里改用 3 次幂的**快速收窄**：t=0 时仍留 0.30（小髻顶），
        #   到 t=0.34 涨到 1.0（颅侧最宽），形状是「小髻 + 张开的发团」。
        u = t / 0.34
        return hw_mid * (0.30 + 0.70 * (u ** 0.62))
    if t < 0.62:
        u = (t - 0.34) / 0.28
        return hw_mid + (hw_low - hw_mid) * u
    # ★ 末端必须**收得很细**（到 0.10），否则整团头发是一块齐肩的碗。
    # 大肥鱼的头发在头颅以下收成几绺垂发，越往下越窄；给 0.58 的残宽会让
    # 160px 下读作「扣在头上的头盔」或「一把伞」。
    u = (t - 0.62) / 0.38
    return hw_low * (1.0 - 0.90 * (u ** 1.35))


def _thick_outline(img, grow=_OUTLINE_GROW, color=_OUTLINE_COLOR,
                   strength=_OUTLINE_STRENGTH):
    """统一的粗描边环：alpha 膨胀减原形 → 填浅墨色 → 压在底层。

    大肥鱼的外轮廓是**粗而浅**的深灰（中位 73,75,72），不是纯黑细线。上一版轮廓
    中位 (46,52,67) 偏暗偏细，在 160px 屏幕上读不出形状。
    """
    a = img.split()[3]
    ring = a.filter(ImageFilter.MaxFilter(grow * 2 + 1))
    ring = np.asarray(ring).astype(np.float32)
    a0 = np.asarray(a).astype(np.float32)
    ring = np.clip(ring - a0, 0, 255) / 255.0 * strength
    ink = np.zeros((img.size[1], img.size[0], 4), np.float32)
    ink[:, :, 0], ink[:, :, 1], ink[:, :, 2] = color
    ink[:, :, 3] = ring * 255.0
    ink = Image.fromarray(np.clip(ink, 0, 255).astype(np.uint8), "RGBA")
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    out.alpha_composite(ink)
    out.alpha_composite(img)
    return out



def _cover_face_for_back(img):
    """背视：把「正面的头」换成程序化后脑。

    为什么不再用立绘纹理：旧实现从立绘 `crop` 真发丝（`_hair_tex`）再贴一颗立绘银
    发饰。那套是**暖棕写实发丝**，与前面三个方向新画的蓝灰发团不是一种东西 —— 背视
    会突然变成「一个棕发真人后脑」，比不换还跳。这里只用 `C_HAIR` 系列色块重画。

    层序（顺序错了就会被下一条盖住）：
      1. 高马尾（画在后脑**后面**，只从两侧与下缘露出一点）
      2. 后脑：竖向渐变 + 左上柔光 + 下缘一道暗压 + 两缕极淡分缕
      3. 银箍短弧 + 小髻（都**不写进轮廓**，只作轮廓内的装饰）
    """
    x0, y0, x1, y1 = head_box()
    cx = (x0 + x1) * 0.5
    hw = (x1 - x0) * 0.5
    head_top = float(y0)
    chin = float(y1)
    hh = max(1.0, (chin - head_top) * 0.5)

    # 遮罩：头段的真实 alpha（含下巴以下一小条脖子，避免「头发球下面一圈肉色」）
    #
    # ★ 下界必须取 `C_NECK_Y`（头段映射的真实终点），不能用 `head_box()[3]`。
    # `head_box()` 量的是**有内容的 alpha 末端**：立绘的下巴/颈侧肤色在映射后
    # 落在 y≈124 附近收尖，但头段一直映射到 144。用 124 收割，124..144 那 20px
    # 立绘头发/肤色就整条露出来 —— 背视图后脑下方会出现一道横线 + 一片棕色发丝
    # （`_dbg_b20_up.png` 正中那条硬边）。
    ua = np.asarray(img)
    alpha = ua[:, :, 3]
    msk_arr = np.where(alpha > 64, 255, 0).astype(np.uint8)
    top_i = max(0, int(head_top) - 1)
    bot_i = min(FH, int(C_NECK_Y) + 3)
    msk_arr[:top_i] = 0
    msk_arr[bot_i:] = 0
    msk = Image.fromarray(msk_arr, "L")

    # ★ 后发下沿要**收成圆弧**，不能和头一样宽地直切下去。
    # 头段映射在 `C_NECK_Y` 处一刀切；只按 alpha 收割，后脑下方是一条与头同宽的
    # 平底 —— 背视图读作「扣着一顶宽檐帽」（`_q6_up.png` 中部那圈黑檐）。
    #
    # 做法：在 `chin` 附近往下，逐行把宽度从「头宽」收成「颈宽」，超出这条收窄
    # 曲线的像素从 mask 里**乘掉**（不是补上去）。这样后脑是个下半收圆的球，
    # 下面接着窄脖子，和正/侧视的剪影是同一个形体。
    # ★ 收窄必须作用到**整张图**的 alpha，而且必须**从最宽行开始**往下收。
    # 前两版都错在同一个地方：拿 `hw`（= 头 bbox 半宽）当基准，而实际内容半宽比它
    # 小十几像素 → 收窄曲线整个落在内容外面，一个像素都没切掉（`_q8_up.png` 与
    # `_q7_up.png` 逐字节相同就是这个原因）；而且起点取在 `chin` 附近，宽的那一大片
    # 在起点以上完全没动。
    #
    # 现在：先量出「头段最宽的那一行」和「该行的实测半宽」，从那一行起按 1.00 → 0.52
    # 逐行收紧，切掉超出部分。这样后脑是个下半收圆的球，下面接着窄脖子，与正/侧视
    # 的剪影是同一个形体；不作弊的话背视会是一顶「宽檐帽」。
    a_now = np.asarray(img)[:, :, 3]
    yw_lo, yw_hi = int(max(0, head_top)), int(min(FH - 1, chin))
    best_y, best_w = yw_lo, 0
    for yy in range(yw_lo, yw_hi + 1):
        idx = np.nonzero(a_now[yy] > 64)[0]
        if len(idx) and (idx.max() - idx.min() + 1) > best_w:
            best_w, best_y = int(idx.max() - idx.min() + 1), yy
    y_start = float(best_y)
    # 收窄终点 = 脖子（`C_NECK_Y`），收得更狠（0.34）让后脑下缘是圆的
    cbot = min(float(FH - 1), C_NECK_Y + 1.0)
    span = max(2.0, cbot - y_start)
    pts_l, pts_r = [], []
    for i in range(21):
        uu = i / 20.0
        yy = y_start + span * uu
        idx = np.nonzero(a_now[min(FH - 1, int(round(yy)))] > 64)[0]
        cur = (idx.max() - idx.min() + 1) * 0.5 if len(idx) else best_w * 0.5
        # 收窄幅度取 0.78（不是 0.34）：0.34 会把后脑收成一颗「水滴」，下方身体却是
        # 98px 宽的直角块，两者之间形成 30px 的横向台阶 —— 读作「一颗灯泡架在方盒子
        # 上」（`_qH_up.png`）。收到 0.78 时后脑下缘 ≈95px，正好接上身体顶边的 98px，
        # 台阶消失，同时也不再有「与头同宽的一条平底帽檐」。
        ww = max(13.0, cur * (1.00 - 0.22 * (uu ** 1.15)))
        pts_l.append((cx - ww, yy))
        pts_r.append((cx + ww, yy))
    # ★ 底色必须是 **0**。第一版写成 `Image.new("L", (FW, FH), 255)` 再画一个
    # `fill=255` 的多边形 —— 整张纸本来就全白，画白多边形等于没画，乘完一个像素都
    # 不掉（连续三版背视「宽檐帽」没修好就是这个原因，`_q7/_q8/_q9_up.png` 三张
    # 图逐字节相同即为证据）。正确做法：底 0，把**要保留的区域**用 255 画出来。
    #
    # ★ 用 numpy 逐行矩形而不是 `ImageDraw.polygon`：多边形在两条边之间做插值，
    # 收到边界上会留下 alpha 84~229 的半透明残片（`_qI_up.png` 两侧那两小块灰片），
    # 再被 `_thick_outline` 一描就成了两块「挂件」。逐行矩形是硬边，边界外一律 0。
    _nk = np.zeros((FH, FW), np.uint8)
    _i0 = int(round(y_start))
    _i1 = int(round(cbot))
    for _yy in range(max(0, _i0), min(FH, _i1 + 1)):
        _uu = (_yy - y_start) / max(1.0, span)
        _idx = np.nonzero(a_now[_yy] > 64)[0]
        _cur = (_idx.max() - _idx.min() + 1) * 0.5 if len(_idx) else best_w * 0.5
        # 收窄幅度取 0.22（不是 0.66）：0.66 会把后脑收成一颗「水滴」，下方身体却是
        # 98px 宽的直角块，两者之间形成 30px 的横向台阶 —— 读作「一颗灯泡架在方盒子
        # 上」（`_qH_up.png`）。收到 0.78 时后脑下缘 ≈95px，正好接上身体顶边的 98px。
        _ww = max(13.0, _cur * (1.00 - 0.22 * (_uu ** 1.15)))
        _xa = max(0, int(round(cx - _ww)))
        _xb = min(FW, int(round(cx + _ww)) + 1)
        _nk[_yy, _xa:_xb] = 255
    # ★ 必须**逐行**算宽度，不能 21 段采样再画矩形 —— 分段会在段与段之间留下
    # 1~2px 的横向台阶，`_thick_outline`（MaxFilter 3px）把每一级台阶都描成一道
    # 小横杠，屏幕上就是「两侧各挂一小块灰片」（`_qJ_up.png` 左右那两块）。
    narrow = Image.fromarray(_nk, "L")
    # 收窄曲线只作用于 `y_start`..`cbot` 这一段：
    # · `y_start` 以上是完整的头，保持原样；
    # · `cbot` 以下是**身体**（裙摆/腿/靴），必须原样保留 —— 第一版忘了这一块，
    #   `putalpha` 把 y>150 的整个人都抹掉了，背视只剩一个悬空的头（`_qC_up.png`）。
    above = Image.new("L", (FW, FH), 0)
    ad = ImageDraw.Draw(above)
    ad.rectangle([0, 0, FW, int(y_start)], fill=255)
    ad.rectangle([0, int(cbot), FW, FH], fill=255)
    narrow = ImageChops.lighter(above, narrow)
    # ★ 收窄必须作用到**整张图**，不能只作用 `lay`。
    # `lay` 只是后脑的渐变/柔光；真正那块又宽又平的黑，是下面 `_back_hair` 画的
    # 发团（它在 `_place_upper` 之前画，所以正/侧/背视里都被身体挡住，只有背视
    # 会在 `C_NECK_Y` 之上露出来）。只裁 `lay` 时，背视仍会看到「一圈比头还宽的
    # 黑檐」（`_q7_up.png`）。
    # ★ 收窄必须**同时**作用于三处，缺一处就会前功尽弃：
    #   ① `msk` —— 后脑渐变/柔光/马尾全是按它乘 alpha 的；
    #   ② `img` 的 alpha —— `_back_hair` 画的发团本来就宽（它在身体后面，正/侧视
    #      被挡住，只有背视会露出来）；
    #   ③ 必须在 `img.alpha_composite(lay)` **之前**改 `msk` —— 只改 `img` 而不改
    #      `msk` 的话，最后合成 `lay` 时那一圈宽渐变会把空洞重新填满（实测
    #      y=120..145 的 span 在 putalpha 之后仍是 37..153，一像素没动）。
    msk = ImageChops.multiply(msk, narrow)
    # ★ 头段的 alpha **直接换成 `msk`**，不要再乘 —— 逐行多边形收窄会在轮廓上留下
    # 一级级台阶（实测 `_qF_up.png` 两侧像锯齿裙边）。`msk` 本身来自真实 alpha 轮廓
    # + 圆下缘，逐行宽度变化是连续的，替换后剪影干净。
    # 只替换 [top_i, bot_i) 这一段，脖子以下的身体原样保留。
    #
    # ★★ 必须用 `img.paste(...)` **原地改**，不能 `img = Image.fromarray(...)` 重新绑定
    # 变量：调用方 `draw_char()` 写的是 `_cover_face_for_back(img)`（不接收返回值），
    # 靠的就是原地修改。重新绑定会让整个函数白跑 —— 实测背视退回「正面的脸直接
    # 糊在后脑上」（`_qG_up.png`：脸颊、眼睛、下巴全露出来）。
    _arr = np.asarray(img).copy()
    _mk = np.asarray(msk)
    _arr[top_i:bot_i, :, 3] = _mk[top_i:bot_i, :]
    img.paste(Image.fromarray(_arr, "RGBA"), (0, 0))

    lay = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))

    # ---- 1) 高马尾：细长一条，从颅顶偏后垂下，只比轮廓宽一点点 ----
    pon_top = head_top + hh * 0.62
    pon_bot = chin + hh * 0.30
    pw_t = hw * 0.26
    pw_b = hw * 0.15
    pd = ImageDraw.Draw(lay)
    pd.polygon([(cx - pw_t, pon_top),
                (cx - pw_t * 1.14, pon_top + (pon_bot - pon_top) * 0.48),
                (cx - pw_b, pon_bot), (cx + pw_b, pon_bot),
                (cx + pw_t * 1.14, pon_top + (pon_bot - pon_top) * 0.48),
                (cx + pw_t, pon_top)], fill=C_HAIR + (255,))
    pd.ellipse([cx - pw_b * 1.20, pon_bot - hh * 0.20,
                cx + pw_b * 1.20, pon_bot + hh * 0.10], fill=C_HAIR + (255,))
    # 马尾根部一道暗压，让它和后脑分开（否则两块同色拼成一片）
    pd.rectangle([cx - pw_t * 0.62, pon_top - hh * 0.02,
                  cx + pw_t * 0.62, pon_top + hh * 0.06], fill=C_HAIR_D + (255,))

    # ---- 2) 后脑：竖向渐变 + 左上柔光 + 下缘暗压 ----
    grad = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    gtop = int(max(0, head_top - 1))
    # ★ 渐变必须覆盖**整个 mask**（含上面那块下沿圆弧），否则 mask 内没有 RGB 的
    # 行是 (0,0,0) 且被 `putalpha(msk)` 提成不透明 → 后脑下方一条**纯黑横带**
    # （实测 y=148..154 的像素是 (0,0,0,255)，`_dbg_b22_up.png` 正中那条）。
    gbot = int(min(FH, C_NECK_Y + 16))
    for yy in range(gtop, gbot):
        t = (yy - gtop) / max(1.0, float(gbot - gtop))
        # ★ 只走 55% 到 `C_HAIR_D`。走满的话后脑下半段是 (36,32,40) 一片，
        # 160px 下读作「头发下面一条纯黑带」，把头和身体切成两块
        # （`_dbg_b23_up.png` y≈124..152 那段）。分缕 + 下缘暗压已经足够压暗。
        u = t * 0.55
        c = tuple(int(round(C_HAIR[k] + (C_HAIR_D[k] - C_HAIR[k]) * u)) for k in range(3))
        gd.line([(0, yy), (FW, yy)], fill=c + (255,))
    grad.putalpha(msk)
    lay.alpha_composite(grad)

    sheen = Image.new("L", (FW, FH), 0)
    ImageDraw.Draw(sheen).ellipse([cx - hw * 0.92, head_top + hh * 0.10,
                                   cx - hw * 0.02, head_top + hh * 1.16], fill=255)
    sheen = sheen.filter(ImageFilter.GaussianBlur(hh * 0.36)).point(lambda v: int(v * 0.55))
    shl = Image.new("RGBA", (FW, FH), C_HAIR_L + (0,))
    shl.putalpha(ImageChops.multiply(sheen, msk))
    lay.alpha_composite(shl)

    gloom = Image.new("L", (FW, FH), 0)
    ImageDraw.Draw(gloom).ellipse([cx - hw * 0.20, chin - hh * 0.46,
                                   cx + hw * 1.02, chin + hh * 0.30], fill=255)
    gloom = gloom.filter(ImageFilter.GaussianBlur(hh * 0.30)).point(lambda v: int(v * 0.42))
    gll = Image.new("RGBA", (FW, FH), C_HAIR_D + (0,))
    gll.putalpha(ImageChops.multiply(gloom, msk))
    lay.alpha_composite(gll)

    # 两缕极淡分缕（屏幕上 0.5px 级）：没有它后脑是一块均匀深色，读作「戴了头盔」
    strand = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    sd = ImageDraw.Draw(strand)
    for sgn in (-1, 1):
        for k, (ox, tx) in enumerate(((0.16, 0.46), (0.34, 0.68))):
            x_a = cx + sgn * hw * ox
            x_b = cx + sgn * hw * tx
            y_a = head_top + hh * 0.10
            y_b = chin - hh * (0.06 + 0.10 * k)
            pts = []
            for i in range(11):
                u = i / 10.0
                xx = x_a + (x_b - x_a) * u + sgn * hw * 0.10 * math.sin(u * math.pi)
                pts.append((xx, y_a + (y_b - y_a) * u))
            sd.line(pts, fill=C_HAIR_L + (105,), width=max(1, int((1.7 - k * 0.25) * HAIR_SS)),
                    joint="curve")
    strand = strand.filter(ImageFilter.GaussianBlur(0.5))
    lay.alpha_composite(strand)

    # ---- 3) 高马尾：**垂在后背上的发束**，不是画在后脑球里的一块亮斑 ----
    # 沈青崖的身份特征 = 黑发 + 银箍 + 高马尾。背视若只留一个光秃后脑球，就认不出
    # 是谁（前一版就是这样）。
    #
    # ★ 之前把马尾画在**后脑内部**（`t_top = head_top + hh*0.20`、`t_bot = chin + hh*0.10`，
    # 颜色比周围亮 0.18），6× 目检读作「蛋壳上的一道裂缝」—— 因为它在轮廓里面，
    # 亮斑没有形体，只像一块污渍；两侧的暗缝又像刻上去的划痕（`_chk_up6.png`）。
    # 现在改成从**颈后**垂到**后背上**的一束头发：整条都在后脑轮廓之外，压在白色
    # 衣袍上，深浅对比天然成立，剪影上多出一条垂坠，一眼就能读出「这人有马尾」。
    tail = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    td = ImageDraw.Draw(tail)
    t_top = chin - hh * 0.12          # 起于颈后（略高于下巴线，被后脑压住一点）
    # ★ 长度必须落回**轮廓之内**（`bot_i = C_NECK_Y + 3`，即 y≈147）。
    # 垂到后背（`chin + hh*1.15`≈185）时，这一段超出了后脑 mask 的下界，于是：
    # ① 上面几行有 RGB 但 alpha 只有部分（`lay` 被 `msk` 乘过）；
    # ② 到了 y≈160 以下，`C_HAIR` 与后脑渐变同色叠在一起，两条竖条被画到 y=228 的
    #    衣摆上，5× 目检读作「裙子上挂着两条蓝色吊带」（`_q5_up.png`）。
    # 背视在屏幕上只有 160px 高、后脑只有 ~70px，马尾只要**从扎点往下露一小截**，
    # 就能读出「这人有高马尾」，不需要真的画到后背。
    t_bot = chin + hh * 0.34          # 颈后一截（≈y 157，仍在轮廓内）
    n_t = max(8, int(t_bot - t_top))
    for j in range(n_t):
        u = j / max(1.0, n_t - 1.0)
        yy = t_top + (t_bot - t_top) * u
        # 上宽下尖，中段略鼓（长发束的自然形状），末端收成尖
        w = hw * (0.30 + 0.08 * math.sin(u * math.pi)) * (1.0 - 0.62 * u ** 1.9)
        xc = cx + hw * 0.05 * math.sin(u * math.pi * 1.2)
        # 越往下越暗（离光远），上端亮一档与后脑接上
        f = 0.34 * (1.0 - u) + 0.06
        c = tuple(int(round(C_HAIR[k] + (C_HAIR_L[k] - C_HAIR[k]) * f)) for k in range(3))
        td.line([(xc - w, yy), (xc + w, yy)], fill=c + (255,), width=1)
    # 上端接缝：让它和后脑连成一体，不能留一道横线
    td.ellipse([cx - hw * 0.34, t_top - hh * 0.16, cx + hw * 0.34, t_top + hh * 0.16],
               fill=C_HAIR + (255,))
    tail = tail.filter(ImageFilter.GaussianBlur(1.2))
    # 裁进后脑轮廓：马尾是「头发的一部分」，不是披在衣服上的飘带。
    # 不裁的话发束会顺着后背一路画到衣摆上（见上面 `t_bot` 的注释）。
    tail.putalpha(ImageChops.multiply(tail.split()[3], msk))
    lay.alpha_composite(tail)
    # 发束中线一道极淡的明暗（同色系，只差一点亮度），否则整束是一块平色
    mid = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    md2 = ImageDraw.Draw(mid)
    for j in range(n_t):
        u = j / max(1.0, n_t - 1.0)
        yy = t_top + (t_bot - t_top) * u
        w = hw * 0.055
        if yy > t_bot - (t_bot - t_top) * 0.06:
            break
        md2.line([(cx - w, yy), (cx + w, yy)], fill=C_HAIR_L + (70,), width=1)
    mid = mid.filter(ImageFilter.GaussianBlur(1.0))
    lay.alpha_composite(mid)
    # 银箍：绑在**发髻下面**（颅顶处），不是绑在后颈。
    # 曾经把这道弧画在 `t_top`（≈下巴线）附近，5× 目检读作「后脑底部一道笑起来的
    # 嘴巴」（`_qN_4dir_real160.png` 背视正中那条亮弧）—— 因为 `t_top` 是马尾起点，
    # 而马尾起点在颈后，视觉上正好是「嘴」的位置。银箍的语义是「束发的箍」，
    # 必须贴在发髻下方。
    bd = ImageDraw.Draw(lay)
    band_rx = C_HEAD_HW * 0.17
    band_y0 = C_HEAD_TOP + C_HEAD_HW * 0.19 * 1.05
    bd.arc([cx - band_rx, band_y0 - C_HEAD_HW * 0.10,
            cx + band_rx, band_y0 + C_HEAD_HW * 0.12],
           200, 340, fill=C_BUN_BAND + (225,), width=max(1, int(1.5 * HAIR_SS)))
    # 试过在这里画一道银箍短弧 + 一颗小髻（`arc(238,302)` 跨在 `head_top-3..+27`）。
    # 问题：弧的中点正好被后画的丸子盖住，只剩左右两截露在外面，读作「头顶插着
    # 两根亮棍」；丸子本身又是一块比周围亮的色块，6× 目检像「颅顶贴了块膏药」
    # （`_uuidup6x.png`）。而背视在屏幕上是 160px 高、头只有 ~70px，这点装饰全是噪音。
    # 银箍只在正/侧视（`_back_hair` 里）出现 —— 那里它贴着发际线，能被读成发箍。
    # 背视保留干净圆顶 + 分缕 + 下方马尾即可。

    # ★ 整个 `lay` 再按 `narrow` 裁一次。
    # `narrow` 只作用到了 `msk` 与 `img`，但 `lay` 里最早画的那条马尾多边形
    # （`pd.polygon`，直接画在 `lay` 上、**没有**乘 `msk`）会在收窄区外留下一截；
    # 加上 `_thick_outline` 的 MaxFilter 把它一笔，屏幕上就是「两侧各挂一块灰片」
    # （`_qK_up.png` 左右那两块）。这里一次性把它裁干净。
    lay.putalpha(ImageChops.multiply(lay.split()[3], narrow))
    img.alpha_composite(lay)


def draw_char(direction, frame, anim="walk"):
    poses = _WALK_POSES if anim == "walk" else _RUN_POSES
    dtb = _WALK_DEFORM if anim == "walk" else _RUN_DEFORM
    pose = poses[frame % len(poses)]
    bob = pose[4]
    bend, squash, head, head_rot, hem = dtb[frame % len(dtb)]

    side = direction in ("left", "right")
    flip = direction == "left"
    up = direction == "up"

    img = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))

    # 1) 腿在小鞋层面先画（会被衣摆盖住上半段）
    legs = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    _legs(legs, side, pose, anim, face=(-1 if flip else 1))
    img.alpha_composite(legs)

    # 1.5) 垫底的发团（光滑发量）—— 返回它的轮廓遮罩，下一步用来**裁立绘的头发**。
    img, hair_msk = _back_hair(img, side=side, flip=flip)

    # 2) 上身落位 + Live2D 式形变
    up_layer = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    _place_upper(up_layer, side, flip, bob)

    # 2.3) 把立绘自己的头发裁进发团轮廓里。
    #
    # 只裁**头段**（发顶到下巴），躯干/衣摆照旧 —— 发团的遮罩也只在头段有意义。
    # 裁完立绘那条扇贝状碎发边就没了，外形由发团独家决定，立绘只提供团内部的纹理。
    a = np.asarray(up_layer).astype(np.float32)
    hm = np.asarray(hair_msk).astype(np.float32) / 255.0
    y0h = max(0, int(C_HEAD_TOP))
    y1h = min(FH, int(C_NECK_Y))
    gain = np.ones((FH, FW), np.float32)
    gain[y0h:y1h, :] = hm[y0h:y1h, :]
    a[:, :, 3] *= gain
    up_layer = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")

    # 2.5) 朝向前方的三个方向：把立绘上的**写实脸**换成 Q 版脸。
    #      必须在 warp 之前画，这样头部的旋转/偏摆会带着五官一起动（否则脸会
    #      留在原地、头转走了 —— 比不形变还假）。背视换整颗头，不需要脸。
    if not up and _USE_CHIBI_FACE:
        up_layer = _chibi_face(up_layer, C_HEAD_TOP - 6.0, side=side, hair_msk=hair_msk)

    up_layer = _warp_upper(up_layer, bend=bend, squash=squash, head=head,
                           head_rot=head_rot, hem=hem)
    img.alpha_composite(up_layer)

    # 3) 背视：换掉脸
    if up:
        _cover_face_for_back(img)

    # 4) 发髻已在 `_back_hair` 里并进发团（不单独画球，避免「头顶顶个碗」）

    # 5) 统一粗描边
    return _thick_outline(img)


# ---------------------------------------------------------------------------
#  出表
# ---------------------------------------------------------------------------
def build_sheet():
    sheet = Image.new("RGBA", (FW * COLS, FH * ROWS), (0, 0, 0, 0))
    for r, dirn in enumerate(DIRS):
        for c in range(COLS):
            sheet.alpha_composite(draw_char(dirn, c, "walk"), (c * FW, r * FH))
    return sheet


def build_run_sheet():
    sheet = Image.new("RGBA", (FW * RUN_COLS, FH * ROWS), (0, 0, 0, 0))
    for r, dirn in enumerate(DIRS):
        for c in range(RUN_COLS):
            sheet.alpha_composite(draw_char(dirn, c, "run"), (c * FW, r * FH))
    return sheet


def report():
    """打印与大肥鱼同口径的测量，用于验收比例是否达标。"""
    for dirn in DIRS:
        fr = draw_char(dirn, 0, "walk")
        a = np.asarray(fr)
        al = a[:, :, 3]
        ys, xs = np.nonzero(al > 128)
        W, H = int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)
        head_w = 0
        for yy in range(ys.min(), ys.min() + int(H * 0.5)):
            row = np.nonzero(al[yy] > 128)[0]
            if len(row):
                head_w = max(head_w, row.max() - row.min() + 1)
        body_w = 0
        for yy in range(ys.min() + int(H * 0.5), ys.max() + 1):
            row = np.nonzero(al[yy] > 128)[0]
            if len(row):
                body_w = max(body_w, row.max() - row.min() + 1)
        rgb = a[:, :, :3][al > 128].astype(np.float32)
        lum = rgb.mean(axis=1)
        print("%-5s bbox=(%d,%d,%d,%d) W=%d H=%d aspect=%.3f head=%.0f%% widest=%s "
              "lum=%.0f [%d..%d] fill=%.0f%%" % (
                  dirn, xs.min(), ys.min(), xs.max(), ys.max(), W, H,
                  W / float(H), 100.0 * head_w / W, "Y" if head_w >= body_w else "N",
                  lum.mean(), np.percentile(lum, 5), np.percentile(lum, 95),
                  100.0 * H / FH))


def main(argv):
    if "--preview" in argv:
        sc = 3
        bg = Image.new("RGB", (FW * sc * 4 + 40, FH * sc + 30), (240, 242, 248))
        d = ImageDraw.Draw(bg)
        for i, dirn in enumerate(DIRS):
            fr = draw_char(dirn, 0, "walk")
            big = fr.resize((FW * sc, FH * sc), Image.LANCZOS)
            x = 10 + i * (FW * sc + 8)
            bg.paste(big, (x, 26), big)
            d.text((x, 8), dirn, fill=(20, 20, 30))
        out = os.path.join(APP, "_chibi_preview.png")
        bg.save(out)
        print("saved", out, bg.size)
        report()
        return 0

    os.makedirs(OUT_DIR, exist_ok=True)
    s1 = build_sheet()
    s1.save(os.path.join(OUT_DIR, "player_shenqingya.png"))
    print("saved player_shenqingya.png", s1.size)
    s2 = build_run_sheet()
    s2.save(os.path.join(OUT_DIR, "player_shenqingya_run.png"))
    print("saved player_shenqingya_run.png", s2.size)
    report()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
