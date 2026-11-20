# 【已停用 · 勿运行】这不是现役产线。现役是 `tools/art/hd_char_chibihead.py`
#   （立绘头 + 程序化 Q 版躯干，见 docs/DEVELOPMENT_LOG.md 第五之十二节）。
#   本文件保留仅供追溯：跑它会把 godot/assets/char/player_shenqingya*.png 覆盖成旧版。
"""【已停用 · 勿运行】

用户判决：「这像个纸片人一样」。立绘上半身是刚体、只有腿在动。
**现役产线是 `hd_char_chibihead.py`**。

--- 以下为原始说明 ---

主角精灵表：立绘上半身 + 程序化腿脚。

=== 为什么这样做（用户 m01923 / m03372 拍板）===
用户原话：「人物的高清图不是已经有了吗，不能按照这个来建模吗」「已经有高清图片，现在要高清人物进行2D建模」。
前面试过的路线全部被否决：
  - hdq_upscale (BICUBIC)  → 用户「你这只是放大」
  - hd2d (EPX)             → 用户「人物还是不符合 HD 2D 的设计」
  - hdq_char3 (手绘 Q 版)  → 用户「完全不一样」
  - hd2d_octopath 192×240  → 4× 目检仍是一眼像素格（本仓库 hd_char_src.py）
  - hd_char_hd.py 纯矢量重画 → 迭代 23 版仍不达标（脸型/头发/质感）
  - 把立绘「头」贴到矢量身体 → 厚涂头 × 扁平矢量身，风格断裂

用户在本轮三选一中明确选择：
  **立绘上半身 + 程序化腿脚，做四方向行走**（左右镜像、背面重画头发）。

=== 真值分工 ===
  godot/assets/portrait/shenqingya.png (400×500 水彩半身立绘)
      → 头部、躯干、衣饰、配色（全部原样搬用，不做重绘）
  程序化部分
      → 腿脚、靴子、走步姿态、帧底无阴影（阴影交给运行时 player.gd 的 _make_shadow）

=== 契约（rig-godot 的 tests/verify_player_sheet.gd 会校验）===
  player_shenqingya.png      768×960  (4 列 × 4 行, 单帧 192×240)
  player_shenqingya_run.png 1152×960  (6 列 × 4 行, 单帧 192×240)
  两表帧高必须都是 240。
  行序 = Chibi.ROW_DOWN=0 / ROW_LEFT=1 / ROW_RIGHT=2 / ROW_UP=3。

用法：
  python tools/art/hd_char_sheet.py            # 出两张表
  python tools/art/hd_char_sheet.py --preview  # 只出预览图
"""

import math
import os
import sys

import numpy as np

from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

PORTRAIT = os.path.join(APP, "godot", "assets", "portrait", "shenqingya.png")
OUT_DIR = os.path.join(APP, "godot", "assets", "char")

FW, FH = 192, 240
COLS, ROWS = 4, 4
RUN_COLS = 6
DIRS = ("down", "left", "right", "up")

# ---------------------------------------------------------------------------
#  立绘坐标（crop 到 alpha bbox 后的 400×453 画布上实测）
# ---------------------------------------------------------------------------
P_HAIR_TOP = 14.0     # 发顶
P_CHIN = 139.0        # 下巴（肤色 bbox 下沿）
P_HEM = 361.0         # 衣摆实色下沿。实测立绘 y<=361 整行仍有 alpha=255 实心像素；
                      # 362 起整行峰值骤降到 243，376 之后是横铺整个衣摆的淡影 ——
                      # 淡影裁进来缩放后会摊成一条白雾横带（踩过两次），所以取 361。
P_BODY_TOP = 6.0      # 帧内顶部留白（见 PLACE_Y）

# 立绘内容列的实心范围（不是 alpha bbox！）
#   alpha bbox 是 x=0..399，但 x=276..399 只剩 alpha≤94 的右袖淡影（几乎看不见）。
#   裁到实心列 + 以 P_AXIS_X 为中心开窗（宽度仍是 274），身体才在窗中心。
#   这一步是「上身、下身错乱」的第一层修复（原先是拿 400 宽画布居中 → 整体偏左 28.7px）。
P_BODY_X0 = 0.0       # 实心列起点（alpha>128 且该列 ≥3 个不透明像素）
P_BODY_X1 = 274.0     # 实心列终点

# 扶正之后的裁剪窗（见 _delean）。宽度保持 274，中心落在 P_AXIS_X 上。
P_DELEAN_X0 = 1.0
P_DELEAN_X1 = 275.0

# 人物竖直中轴在立绘坐标系里的 x。
#   立绘**不是左右对称的**，而且整个人是**斜的**：逐行取「最大连通段中心」
#   （避开两侧甩出去的长袖飘带，346 行样本）做稳健线性拟合，得到
#       center(y) = -0.0676 * y + 150.2     残差中位 1.16px、最大 2.99px
#   也就是从头顶 y=30 的 x≈148，一路斜到衣摆口 y=360 的 x≈126 —— 3.8° 的站姿前倾。
#   这是立绘本身的构图（contrapposto），不是测量误差。
#
#   为什么不能只挑一个 y 对齐：腿接在衣摆口、眼睛看头。锚衣摆口（126），头就偏左 11px；
#   锚头（145），裙口就偏右 8.6px —— 无论选哪个，「上身、下身都错乱」都只修好一半。
#   所以先把立绘**扶正**（_delean 做线性错切，把上面这条斜线拉成竖线），再统一锚到
#   P_AXIS_X。扶正之后头、胸、腰、裙口全在这一条竖线上，腿自然也接得上。
P_AXIS_X = 138.0      # 扶正目标中轴；也是腿接缝处的对齐基准

# 立绘斜线拟合参数（见上）。_delean 用它把每一行平移到 P_AXIS_X 上。
P_LEAN_SLOPE = -0.0676
P_LEAN_INTERCEPT = 150.22

# 头部竖直中轴（立绘坐标）。扶正之后头也在 P_AXIS_X 上，两者取同一个值即可；
# 保留独立常量是因为背视换头仍需要「头自己」的锚点，将来若改扶正策略可单独调。
P_HEAD_AXIS_X = P_AXIS_X


SCALE = 0.455         # 立绘 → 精灵的缩放（361*0.455=164 → 腿长约 60px ≈ 源设计 24%）
PLACE_Y = 6.0         # 立绘贴到帧里的 y
FOOT_Y = 230.0        # 脚底基线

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

# 上身形变参数，与 _WALK_POSES / _RUN_POSES 同序：每项
#   (bend 侧弯px, squash 竖向挤压比, head 头部额外偏摆px, head_rot 头部旋转度, hem 衣摆甩动px)
#
# 幅度怎么定的：这些数字是**帧坐标（192×240）里的像素**，游戏里帧高 240 被缩到屏幕
# 160px（k=0.667），所以屏幕上的位移只有这里的 2/3。第一版取 bend=±2.6 → 屏幕上
# 只有 ±1.7px，在真实尺寸下几乎看不出来（等于没做）。现在按「屏幕上要动 4~5px」反推，
# 取 bend=±6.0/±8.0。上限依据：再往上衣摆会离开双腿、读成「整个人在晃」而不是走路。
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

# 立绘里取到的实际颜色（腿部/靴子/衣摆阴影，保证接缝同色系）
C_PANTS = (70, 83, 112)
C_PANTS_D = (44, 52, 74)
C_BOOT = (52, 57, 74)
C_BOOT_L = (96, 105, 128)
C_HEM_SH = (74, 84, 108)

_por = None


def portrait():
    """立绘画布 + 关键测量（只算一次）。"""
    global _por
    if _por is None:
        im = Image.open(PORTRAIT).convert("RGBA")
        im = im.crop(im.getchannel("A").getbbox())
        _por = im
    return _por


def _delean(im):
    """把立绘的站姿前倾「扶正」（逐行线性错切）。

    立绘不是歪着画的，是**构图上的 contrapposto**：整条身体从头顶到裙口斜了 3.8°，
    逐行最大连通段中心拟合出来是 center(y) = -0.0676*y + 150.2（残差中位 1.16px）。
    只要不平移，无论把哪一段对准腿，另一段就必然错开 —— 这就是「上身、下身都错乱」
    的第三层根因（前两层：用 400 宽画布居中、用全跨度中心当轴）。

    做法：第 y 行整体水平平移 (P_AXIS_X - center(y)) 像素，把那条斜线拉成竖线。
    位移量在 y=0 时是 -12px、y=361 时是 +12px，所以左边缘会补出空白、右边缘会切掉
    一点飘袖 —— 都是可接受的（飘袖本来就在裁剪窗外）。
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


def _scaled_upper():
    """立绘上半身（先扶正、再裁到实心列、裁到衣摆，按 SCALE 缩放）后的 RGBA。

    裁剪窗以 P_AXIS_X 为中心、宽度保持原来的 274 —— 扶正后身体自己就在窗中心，
    后续所有居中逻辑才成立。
    """
    p = _delean(portrait())
    up = p.crop((int(P_DELEAN_X0), 0, int(P_DELEAN_X1), int(P_HEM)))
    w = max(1, int(round(up.size[0] * SCALE)))
    h = max(1, int(round(up.size[1] * SCALE)))
    return up.resize((w, h), Image.LANCZOS)


def upper_x():
    """上身贴进帧后的左上角 x。

    对齐基准是 **P_AXIS_X（扶正后的人物竖直中轴）**，不是裁剪框中心 ——
    裁剪窗是从扶正后的图里截的，它的几何中心就是 P_AXIS_X，两者一致；
    但这里显式写出来，是为了让「谁决定上身横向位置」只有这一个答案。
    所有依赖「上身横向位置」的逻辑都必须走这里，改一处漏一处就会重新错位。
    """
    return int(round(FW * 0.5 - (P_AXIS_X - P_DELEAN_X0) * SCALE))



_UPPER = None


def upper():
    global _UPPER
    if _UPPER is None:
        _UPPER = _scaled_upper()
    return _UPPER


# ---------------------------------------------------------------------------
#  Live2D 式网格形变（warp deformer，在烘焙期做一遍）
# ---------------------------------------------------------------------------
#  为什么要有这一层（用户 m06674「这像个纸片人一样」/ m06682「参考live2d?」）：
#  在加这段之前，上半身在四帧之间是**一整块刚体**，只做整体上下平移 —— 实测把帧间
#  差异按最佳 dy 平移对齐后，剩余差异是 **0 像素（0.00%）**。也就是说头不会滞后、
#  衣摆不会甩、躯干不会侧倾，只有程序化的腿在动。这正是「纸片人」的精确含义。
#
#  做法照搬 Live2D 的 warp deformer：不切件，而是对整层算一个**连续位移场**，再反向
#  双线性采样。因为位移场连续，头发/围巾/衣摆会跟着一起弯，不会出现拆件接缝。
#  烘焙期做 = 运行时零依赖，不动 player.gd、不动 4×4/6×4 切图契约、不动 53 项验收。
#
#  锚点单位是 upper() 图内坐标（164 高），由 draw_char 用 y0 换算到帧坐标。
U_CHIN = P_CHIN * SCALE        # 63.3  下巴
U_NECK = 74.0                  #       颈根（头部旋转的枢轴）
U_WAIST = 122.0                #       腰（衣摆甩动从这里开始）
U_HEM = P_HEM * SCALE          # 164.3 衣摆（竖向挤压的锚点，也是侧弯的支点）
U_TOP = 0.0                    #       发顶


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


def _warp_upper(layer, y0, bend=0.0, squash=0.0, head=0.0, head_rot=0.0, hem=0.0):
    """对**已经贴进帧**的上身层做自由形变，返回同尺寸新层。

    y0 = upper() 贴进帧时的 y（含 bob），用来把 U_* 锚点换算到帧坐标 —— 不传的话
    形变支点会落在帧顶而不是衣摆，整个人像被拎着头发甩。

    五项位移场：
      bend      整体侧弯，(1-t)^1.55 加权 → 衣摆不动、头顶摆幅最大（脚站地上，上身摆）
      head      头部额外偏摆，smoothstep 加权 → 头比躯干多走一点，产生滞后/惯性
      head_rot  头部绕颈点旋转（度），只作用于头部权重区
      hem       衣摆横向甩动，只在下半段且 ^1.8 加速 → 布料末端甩得更多
      squash    竖向挤压，以衣摆为锚点向上压（正值=变矮变壮，负值=拉长）
    """
    src = np.asarray(layer).astype(np.float32)
    h, w = src.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ty = yy - y0                                   # 换到 upper() 坐标系

    t = np.clip((ty - U_TOP) / max(1.0, U_HEM - U_TOP), 0.0, 1.0)
    dx = bend * np.power(1.0 - t, 1.55)

    hwt = np.clip((U_NECK - ty) / max(1.0, U_NECK - U_TOP), 0.0, 1.0)
    hwt = hwt * hwt * (3.0 - 2.0 * hwt)            # smoothstep
    dx = dx + head * hwt

    ewt = np.clip((ty - U_WAIST) / max(1.0, U_HEM - U_WAIST), 0.0, 1.0)
    dx = dx + hem * np.power(ewt, 1.8)

    xs = xx - dx
    ys = yy
    if abs(head_rot) > 1e-6:
        px, py = w * 0.5, y0 + U_NECK
        ang = math.radians(head_rot)
        ca, sa = math.cos(ang), math.sin(ang)
        rx, ry = xx - px, yy - py
        xs = xs + (rx * ca - ry * sa + px - xx) * hwt
        ys = ys + (rx * sa + ry * ca + py - yy) * hwt
    if abs(squash) > 1e-6:
        anchor = y0 + U_HEM
        ys = anchor - (anchor - ys) * (1.0 + squash)

    out = np.clip(_grid_sample(src, xs, ys), 0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


# ---------------------------------------------------------------------------
#  程序化腿脚
# ---------------------------------------------------------------------------
LEG_SS = 3          # 腿在 3× 画布上画，再降采样 → 边缘平滑，不是方块


def _taper(d, p0, p1, w0, w1, color, alpha):
    """在 p0→p1 之间画一段锥形肢体（起点半宽 w0，终点半宽 w1）。"""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy) or 1e-6
    nx, ny = -dy / L, dx / L
    d.polygon([(p0[0] + nx * w0, p0[1] + ny * w0),
               (p1[0] + nx * w1, p1[1] + ny * w1),
               (p1[0] - nx * w1, p1[1] - ny * w1),
               (p0[0] - nx * w0, p0[1] - ny * w0)], fill=tuple(color) + (alpha,))


def _band(d, p0, p1, w0, w1, f_lo, f_hi, color, alpha):
    """沿 p0→p1 的柱体上，横向归一化区间 [f_lo, f_hi]（-1..1）填一条色带。

    用来做柱面明暗：受光侧一条亮带、背光侧一条暗带，比整段纯色更像圆柱。
    """
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy) or 1e-6
    nx, ny = -dy / L, dx / L
    d.polygon([(p0[0] + nx * w0 * f_lo, p0[1] + ny * w0 * f_lo),
               (p1[0] + nx * w1 * f_lo, p1[1] + ny * w1 * f_lo),
               (p1[0] + nx * w1 * f_hi, p1[1] + ny * w1 * f_hi),
               (p0[0] + nx * w0 * f_hi, p0[1] + ny * w0 * f_hi)],
              fill=tuple(color) + (alpha,))


def _leg(img, hip, knee, ankle, hw, color, boot_color, alpha=255, side=False, face=1):
    """一条腿：大腿 -> 膝 -> 小腿 -> 靴，**膝处可自由弯折**。

    为什么改成三点（hip/knee/ankle）而不是原来的「一根柱 + knee_y」：
    旧版收了 knee_y 却没用（内部拿 hip->ankle 的中点当膝），腿是一根不形变的直棍，
    抬脚只是整条腿上下平移。上半身是厚涂立绘、下半身是扁平色块，一动就露馅 ——
    这就是用户说的「纸片人」的第二半（第一半是上身完全不形变，已由 _warp_upper 解决）。

    明暗：受光侧亮带 / 背光侧暗带 / 最深压边 + 膝部关节圆 + 小腿腓肠肌鼓起，
    让柱体有体积感，接近立绘的厚涂光影，而不是纯色矩形。
    """
    S3 = LEG_SS
    w3, h3 = FW * S3, FH * S3
    layer = Image.new("RGBA", (w3, h3), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    Hp = (hip[0] * S3, hip[1] * S3)
    Kp = (knee[0] * S3, knee[1] * S3)
    Ap = (ankle[0] * S3, ankle[1] * S3)

    top_hw = hw * 0.86 * S3
    knee_hw = hw * 0.60 * S3
    calf_hw = hw * 0.58 * S3
    ankle_hw = hw * 0.42 * S3

    lit = tuple(min(255, int(v * 1.22)) for v in color)
    lit2 = tuple(min(255, int(v * 1.09)) for v in color)
    dark = C_PANTS_D
    deep = tuple(int(v * 0.64) for v in color)
    seam = tuple(int(v * 0.72) for v in color)

    # 小腿中点：向受光侧鼓出一点，做出腓肠肌
    Cp = (Kp[0] + (Ap[0] - Kp[0]) * 0.46 - hw * 0.10 * S3,
          Kp[1] + (Ap[1] - Kp[1]) * 0.46)

    def shade(p0, p1, w0, w1):
        _band(d, p0, p1, w0, w1, -1.0, -0.26, lit, alpha)
        _band(d, p0, p1, w0, w1, -0.26, 0.06, lit2, alpha)
        _band(d, p0, p1, w0, w1, 0.50, 1.0, dark, alpha)
        _band(d, p0, p1, w0, w1, 0.80, 1.0, deep, alpha)

    # ---- 大腿 ----
    _taper(d, Hp, Kp, top_hw, knee_hw, color, alpha)
    shade(Hp, Kp, top_hw, knee_hw)
    # 大腿两道布褶
    for f in (-0.42, 0.18):
        d.line([(Hp[0] + (Kp[0] - Hp[0]) * 0.22, Hp[1] + (Kp[1] - Hp[1]) * 0.22),
                (Hp[0] + (Kp[0] - Hp[0]) * 0.80 + f * top_hw * 0.55,
                 Hp[1] + (Kp[1] - Hp[1]) * 0.80)],
               fill=seam + (int(alpha * 0.42),), width=max(1, int(0.9 * S3)))

    # ---- 小腿（两段，中段鼓起） ----
    _taper(d, Kp, Cp, knee_hw, calf_hw, color, alpha)
    _taper(d, Cp, Ap, calf_hw, ankle_hw, color, alpha)
    shade(Kp, Cp, knee_hw, calf_hw)
    shade(Cp, Ap, calf_hw, ankle_hw)
    # 裤脚在踝上收一道紧口
    d.line([(Ap[0] - ankle_hw * 1.05, Ap[1] - 5.0 * S3),
            (Ap[0] + ankle_hw * 1.05, Ap[1] - 5.0 * S3)],
           fill=seam + (int(alpha * 0.55),), width=max(1, int(1.0 * S3)))

    # ---- 膝盖：不画关节 ----
    # 踩过两次：① 第一版画圆盘 + 两侧明暗，8× 目检读成「木偶球关节」；
    # ② 第二版画了膝窝弧线，在 160px 屏幕上是一条悬空的「)」。
    # 结论：这个尺度（腿在屏幕上只有 ~30px 高）画任何明确的膝关节都是噪音。
    # 体积感交给上面的柱面明暗带（shade）就够了 —— 那才是眼睛真正读到的「圆不圆」。
    # 这里只留一道极淡的膝部横褶，alpha 压到 0.18，肉眼几乎看不到但能破掉纯色块。
    _band(d, Kp, (Kp[0], Kp[1] + 1.2 * S3), knee_hw, knee_hw, -0.65, 0.55,
          seam, int(alpha * 0.18))

    # ---- 靴子 ----
    cuff_hw = hw * 0.70 * S3
    shaft_hw = hw * 0.50 * S3
    foot_hw = hw * 0.76 * S3
    fwd = (3.2 if not side else 5.6) * S3 * (1 if face >= 0 else -1)
    heel = 1.5 * S3 * (1 if face >= 0 else -1)
    fy = Ap[1]
    cxm = Ap[0]
    cuff_y = fy - 12.0 * S3

    # 靴筒
    _taper(d, (cxm, cuff_y), (cxm, fy - 3.0 * S3), cuff_hw, shaft_hw, boot_color, alpha)
    _band(d, (cxm, cuff_y), (cxm, fy - 3.0 * S3), cuff_hw, shaft_hw, -1.0, -0.30,
          tuple(min(255, int(v * 1.16)) for v in boot_color), alpha)
    _band(d, (cxm, cuff_y), (cxm, fy - 3.0 * S3), cuff_hw, shaft_hw, 0.55, 1.0,
          tuple(int(v * 0.76) for v in boot_color), alpha)
    # 靴口外翻亮边
    d.rounded_rectangle((cxm - cuff_hw, cuff_y - 1.6 * S3,
                         cxm + cuff_hw, cuff_y + 2.4 * S3),
                        radius=1.6 * S3, fill=C_BOOT_L + (alpha,))
    # 鞋头（圆头，略上翘，朝 face 方向前伸）
    tox = min(0.0, fwd)
    tip = max(0.0, fwd)
    d.ellipse((cxm - foot_hw + tox, fy - 7.4 * S3,
               cxm + foot_hw + tip, fy),
              fill=tuple(boot_color) + (alpha,))
    # 鞋面高光
    d.ellipse((cxm - foot_hw * 0.50 + min(0.0, fwd * 0.5), fy - 6.2 * S3,
               cxm + foot_hw * 0.40 + max(0.0, fwd * 0.5), fy - 2.8 * S3),
              fill=tuple(min(255, int(v * 1.30)) for v in boot_color) + (alpha,))
    # 鞋底
    d.rectangle((cxm - foot_hw + min(0.0, fwd), fy - 1.7 * S3,
                 cxm + foot_hw + max(0.0, fwd), fy),
                fill=(28, 31, 41, alpha))
    # 后跟压暗（heel 带符号：朝向背面时后跟在前方一侧，故 x 区间要按符号排好序）
    hx0 = cxm - foot_hw + min(0.0, heel * 0.4)
    hx1 = cxm - foot_hw + heel * 1.2 if heel > 0 else cxm - foot_hw + heel * 0.4
    d.ellipse((min(hx0, hx1), fy - 5.0 * S3,
               max(hx0, hx1) + abs(heel) * 0.8, fy),
              fill=tuple(int(v * 0.76) for v in boot_color) + (alpha,))

    # ---- 描边（整条腿外缘一圈深墨线，与立绘的墨线风格对齐） ----
    a = layer.split()[3]
    # 外缘环 = 膨胀 - 原形。注意不要再乘 a：环本来就落在 a 之外，乘 a 会把它全抹掉（踩过）
    edge = ImageChops.subtract(a.filter(ImageFilter.MaxFilter(5)), a)
    ink = Image.new("RGBA", (w3, h3), (30, 30, 42, 0))
    ink.putalpha(edge.point(lambda v: int(v * 0.70)))
    layer = Image.alpha_composite(ink, layer)      # 墨线在腿下面，不啃掉腿的轮廓

    layer = layer.resize((FW, FH), Image.LANCZOS)
    img.alpha_composite(layer)


def _hem_mask():
    """衣摆下缘的布料轮廓（带 4 个自然垂坠缺口），用来把「一刀切的直线」变成布边。"""
    m = Image.new("L", (FW, FH), 0)
    from PIL import ImageDraw
    d = ImageDraw.Draw(m)
    u = upper()
    top = int(PLACE_Y)
    bot = int(PLACE_Y + u.size[1])
    left = int(upper_x())
    # 下缘幅度：中间略长、两侧上收，四个小垂坠
    n = 96
    pts = [(left, top)]
    hw_u = u.size[0] * 0.5
    for i in range(n + 1):
        t = i / float(n)
        x = left + u.size[0] * t
        # 下摆整体是一段浅弧（中间低、两侧略收），叠 5 个小扇贝。
        # 振幅必须小：160px 屏幕下 9px 的锯齿会读成「撕破的纸」，3px 才是「布边」。
        arc = 5.0 * (1.0 - ((x - (left + hw_u)) / max(1.0, hw_u)) ** 2)
        scallop = 2.6 * abs(math.sin(t * math.pi * 5.0 + 0.30))
        pts.append((x, bot - 4.0 + arc - scallop))
    pts.append((left + u.size[0], top))
    d.polygon([tuple(map(float, q)) for q in pts], fill=255)
    return m


def _trim_hem(img, scope):
    """把立绘放大后的方角下缘裁成布料边，并在下缘压一道裙摆投影。

    关键：只能裁**立绘自己的**像素。腿是画在裙子下面的，如果对整张图按
    「多边形外=透明」处理，腿会被一起抹掉（这个 bug 踩过一次）。
    做法：把立绘的 alpha 单独取出来当作用域，只在它内部应用裙摆遮罩。
    """
    u = upper()
    ux = int(round(upper_x()))
    uy = int(round(PLACE_Y))

    hem = _hem_mask()
    a = img.split()[3]
    # 立绘底部是**大范围半透明淡影**（y366 行 alpha 峰值只有 218、均值 185，横向铺满整个衣摆），
    # 直接缩放会在裙摆下缘摊成一条横贯全宽的白雾带。所以先把 alpha 硬化成硬边：
    # >=128 视为实心（255），<128 线性拉到 0..255（保住头发外缘的抗锯齿）。
    a = a.point(lambda v: 255 if v >= 128 else int(v * 255 / 128))
    trimmed = ImageChops.multiply(a, hem)          # 裙摆之外=0
    keep_inside = ImageChops.lighter(trimmed, ImageChops.invert(scope))
    final_a = ImageChops.multiply(a, keep_inside)
    img.putalpha(final_a)

    # 注意：这里不画地面投影。运行时 player.gd 的 Shadow 节点已经有一层，
    # 美术端再画会变成双层黑影（rig-godot 实测过脚下亮度偏暗 40%）。
    return final_a


def _draw_legs(img, side, pose, anim, face=1):
    """按姿态表画两条腿。膝/踝是**独立关节点**，抬脚时膝会弯、小腿会后收。

    旧版是「一条直柱 + 整条上下平移」，膝盖自始至终不存在 —— 这就是
    「上半身厚涂 / 下半身扁平柱子」风格断裂的来源（用户 m06674「纸片人」）。
    """
    la, lb, lift_a, lift_b, bob = pose
    span = 1.0 if anim == "walk" else 1.35
    hip_y = P_HEM * SCALE + PLACE_Y - 30.0
    foot_y = FOOT_Y - bob * 2.2
    # 膝在可见段（衣摆 y~170 到脚底 230）的中点上：hip 140 -> foot 230，膝 = 185
    knee_y = foot_y - 45.0

    if side:
        # 侧视：前后错步 + 轻膝弯。
        # 幅度是量出来的：第一版曲线 Kp/Ap 各偏 ±5px → 8× 目检读成「腿被掰断」；
        # 屏幕上腿只有 ~30px 高，膝折超过 ~4px 就不像裤子而像骨折。取 ±3。
        specs = ((la, lift_a, 2.6), (lb, lift_b, -2.6))
        for i, (swing, lift, depth) in enumerate(specs):
            hx = FW * 0.5 - face * swing * 9.0 * span + face * depth
            kx = hx - face * swing * 2.5 * span + face * lift * 3.0
            ax = hx + face * swing * 1.5 * span - face * lift * 3.4
            f = foot_y - lift * 5.0
            ky = knee_y - lift * 2.0
            if i == 1:                            # 后腿压暗，做前后层次
                _leg(img, (hx, hip_y), (kx, ky), (ax, f), 10.0,
                     (54, 64, 90), (42, 47, 62), side=True, face=face)
            else:
                _leg(img, (hx, hip_y), (kx, ky), (ax, f), 10.2,
                     C_PANTS, C_BOOT, side=True, face=face)
    else:
        # 正视/背视：抬起来的那条腿膝盖外顶、踝向内收 —— 形成可读的「>」形折角。
        # 同样保守：帧内 1.6px 只有屏幕 1px（1/0.667），等于没画；但超过 4px 又会断。
        specs = ((la, lift_a, -1.0), (lb, lift_b, 1.0))
        for i, (swing, lift, sgn) in enumerate(specs):
            hx = FW * 0.5 + 14.0 * sgn + swing * 3.0 * sgn
            kx = hx + sgn * (lift * 2.4 + max(0.0, swing) * 1.2)
            ax = hx - sgn * (lift * 2.6 + max(0.0, swing) * 0.8)
            f = foot_y - lift * 5.0
            ky = knee_y - lift * 2.0
            w = 10.2 + abs(swing) * 1.3
            if i == 1:
                _leg(img, (hx, hip_y), (kx, ky), (ax, f), w,
                     (54, 64, 90), (42, 47, 62), face=face)
            else:
                _leg(img, (hx, hip_y), (kx, ky), (ax, f), w,
                     C_PANTS, C_BOOT, face=face)


# ---------------------------------------------------------------------------
#  立绘上身摆放
# ---------------------------------------------------------------------------
def _place_upper(img, side, flip, bob):
    """把立绘上半身贴进帧，返回它实际落下的 alpha 遮罩。

    侧视不能只压扁正面（那样和 down 几乎一样），但**也不能旋转** —— 试过 2.6°，
    读起来是「整个人在倾倒」而不是「身体转到侧面」。改用三件事做侧身：
      ① 横向压缩到 0.76
      ② 整体朝朝向方向平移 3px（重心前移）
      ③ 远离镜头的那半身压暗 12%（前后层次）
    返回遮罩是必须的：_trim_hem 要靠真实落位来裁裙摆，用未压缩的遮罩会漏出方块。
    """
    u = upper()
    # 中轴在 upper() 图里的位置（缩放后）；侧视压缩会连同中轴一起缩放，必须跟着算，
    # 否则压扁后整个人往一侧偏（这是「上下身错位」在侧视上的版本）。
    axis = (P_AXIS_X - P_DELEAN_X0) * SCALE
    if side:
        w = max(1, int(round(u.size[0] * 0.76)))
        u = u.resize((w, u.size[1]), Image.LANCZOS)
        axis *= 0.76
        a = np.asarray(u).astype(np.float32)
        half = int(w * 0.5)
        x0 = half if flip else 0          # flip 后远侧是左半
        a[:, x0:x0 + half, :3] *= 0.88
        u = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")
    if flip:
        u = u.transpose(Image.FLIP_LEFT_RIGHT)
        axis = u.size[0] - axis           # 镜像后中轴翻到另一侧
    # dx 曾经用来「整体朝朝向偏 3px」制造转身感，但侧视中轴已经按衣摆口对齐，
    # 再加偏移会让裙口与腿错开（实测 right 偏离 -4.5px，肉眼就是上下身接不上）。
    # 转身感改由「横向压缩 0.76 + 远侧压暗 0.88」表达就够，这里不再平移。
    dx = 0
    x = int(round(FW * 0.5 - axis)) + dx
    y = int(round(PLACE_Y + bob * 2.2))
    img.alpha_composite(u, (x, y))
    m = Image.new("L", (FW, FH), 0)
    m.paste(u.split()[3], (x, y))
    return m


def _por_crop(box):
    """从立绘（已裁到 alpha bbox）取一块，返回 RGBA。"""
    return portrait().crop(box)


def _tinted(rgba, box_w, box_h):
    return rgba.resize((max(1, int(box_w)), max(1, int(box_h))), Image.LANCZOS)


def _hair_tex(bw, bh, lift=46.0, gain=0.82):
    """立绘头顶的纯发区 → 拉伸 + 提亮抬黑（背面看起来不像黑头套）。"""
    src = portrait().crop((100, 18, 255, 62)).convert("RGB").resize((bw, bh), Image.LANCZOS)
    a = np.asarray(src).astype(np.float32)
    a = np.clip(a * gain + lift, 0.0, 255.0)          # 抬黑：让发丝有层次
    out = Image.fromarray(a.astype(np.uint8), "RGB")
    # 纵向渐变（上亮下暗），先夹到 0..255 再乘
    g = np.linspace(1.06, 0.78, bh).astype(np.float32)
    m = np.clip(g * 255.0, 0, 255).astype(np.uint8)[:, None] * np.ones((1, bw), np.uint8)
    gm = Image.fromarray(m, "L")
    return ImageChops.multiply(out, Image.merge("RGB", (gm, gm, gm)))


def _cover_face_for_back(img, bob):
    """背视：把正面立绘的「脸 + 前襟」换成「后脑 + 高马尾」。

    尺寸全部按立绘实测反推（否则比正面的头大一圈）：
      立绘头 y14..139、最宽 y84 w=81 → 缩到精灵后 头高 ≈57px、头宽 ≈37px → 半宽 hw ≈18.4。

    层序铁律：**高马尾在头后面**。先画马尾、再画后脑、最后画发髻。
    反过来（先画头再画马尾）马尾会糊住整个后脑，读成「一块黑布盖住了头」——
    这个 bug 在这一版里踩过一次，正面看背面时最明显。

    四条硬约束：
      ① 不能贴立绘局部当纹理：crop 自带半透明 alpha，44px 发块拉到 150px 会变竖条纹；
      ② 不能纯色块：像戴头套 —— 必须有上亮下暗的渐变 + 侧边柔光；
      ③ 不能画细线分股：160px 屏幕下会变成几道白色划痕；
      ④ 马尾要**细**：沈青崖是「高马尾」，背面是一束垂到肩胛的辫子，
         不是披风。画成「肩线最宽」的梯形会把整个背糊死。
    """
    u = upper()
    # 头的横向中心：用「上身落位 + 头部自身中轴」，不要再顺手写死一个 135*SCALE 的偏移 ——
    # 那个魔法数是按旧裁剪框（宽 400）算的，裁剪到实心列后必然偏。
    # 头部中轴在立绘里实测 ≈148（y56..136 逐行中位 144~154），比髋部中轴 152 略左。
    cx = upper_x() + (P_HEAD_AXIS_X - P_DELEAN_X0) * SCALE
    head_top = PLACE_Y + 14.0 * SCALE          # 发顶
    chin = PLACE_Y + 139.0 * SCALE             # 下巴
    sh_y = PLACE_Y + 160.0 * SCALE             # 肩线
    hw = 81.0 * SCALE * 0.50                   # 头半宽 ≈ 18.4
    hh = (chin - head_top) * 0.50              # 头半高 ≈ 28.4

    def _grad(y0, y1, c_top, c_bot, mask):
        hgt = max(1, int(y1 - y0))
        ramp = np.linspace(0.0, 1.0, hgt).reshape(hgt, 1, 1).astype(np.float32)
        strip = np.array(c_top, np.float32)[None, None, :] * (1.0 - ramp)               + np.array(c_bot, np.float32)[None, None, :] * ramp
        out = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        out.paste(Image.fromarray(np.tile(strip, (1, FW, 1)).astype(np.uint8), "RGB").convert("RGBA"),
                  (0, int(y0)))
        out.putalpha(ImageChops.multiply(out.split()[3], mask))
        return out

    # ---- 1) 高马尾（在头后面）：从发髻下方垂到肩胛下，细长一束 ----
    # 源像素背视里白袍占比最大、深色只做点缀 —— 马尾必须细，否则整张背读成一块黑。
    pon_top = head_top + hh * 0.74            # 起点在髻下方（后脑上部）
    pon_bot = sh_y + hh * 0.30                # 收梢到肩胛，不拖到腰
    pw_t = hw * 0.42                          # 顶部半宽（明显比头窄）
    pw_b = hw * 0.26                          # 底部收梢
    pk = Image.new("L", (FW, FH), 0)
    pd = ImageDraw.Draw(pk)
    pd.polygon([(cx - pw_t, pon_top),
                (cx - pw_t * 1.10, pon_top + (pon_bot - pon_top) * 0.46),
                (cx - pw_b, pon_bot),
                (cx + pw_b, pon_bot),
                (cx + pw_t * 1.10, pon_top + (pon_bot - pon_top) * 0.46),
                (cx + pw_t, pon_top)], fill=255)
    pd.ellipse((cx - pw_b * 1.16, pon_bot - hh * 0.26, cx + pw_b * 1.16, pon_bot + hh * 0.12), fill=255)
    pk = pk.filter(ImageFilter.GaussianBlur(0.8))
    pon = _grad(pon_top - hh * 0.10, pon_bot + hh * 0.14, (78, 72, 88), (30, 27, 37), pk)
    # 束发暗箍（马尾从髻里出来的收口）
    tie = Image.new("L", (FW, FH), 0)
    ImageDraw.Draw(tie).rectangle((cx - pw_t * 1.12, pon_top - hh * 0.03,
                                   cx + pw_t * 1.12, pon_top + hh * 0.11), fill=255)
    tie = ImageChops.multiply(tie.filter(ImageFilter.GaussianBlur(0.7)), pk)
    pon.paste((24, 22, 30, 255), (0, 0), tie)
    # 左侧柔光拉出圆柱感（不画线）
    sheen2 = Image.new("L", (FW, FH), 0)
    ImageDraw.Draw(sheen2).ellipse((cx - pw_t * 1.02, pon_top,
                                    cx - pw_t * 0.08, pon_bot - hh * 0.12), fill=255)
    sheen2 = sheen2.filter(ImageFilter.GaussianBlur(hh * 0.20)).point(lambda v: int(v * 0.50))
    sl2 = Image.new("RGBA", (FW, FH), (114, 108, 126, 0))
    sl2.putalpha(sheen2)
    pon.alpha_composite(sl2)
    img.alpha_composite(pon)

    # ---- 2) 发梢分两小绺（收在肩胛下方，比主干更暗） ----
    for sgn in (-1, 1):
        lk = Image.new("L", (FW, FH), 0)
        ImageDraw.Draw(lk).polygon([(cx + sgn * pw_b * 0.96, pon_bot - hh * 0.34),
                                    (cx + sgn * pw_b * 1.36, pon_bot + hh * 0.10),
                                    (cx + sgn * pw_b * 0.52, pon_bot + hh * 0.44),
                                    (cx + sgn * pw_b * 0.16, pon_bot - hh * 0.10)], fill=255)
        lk = lk.filter(ImageFilter.GaussianBlur(0.8))
        img.alpha_composite(_grad(pon_bot - hh * 0.36, pon_bot + hh * 0.50,
                                  (38, 34, 45), (12, 11, 17), lk))

    # ---- 3) 后脑（压在马尾之上）：必须是**纹理**，不能是纯色块 ----
    # 纯色渐变会读成「戴了个黑头套」——这个 bug 在本文件里出现过两次。改为：
    # 遮罩用「主椭圆 + 顶部小球」拼出人头形（颅侧最宽、颅顶收窄），
    # 内部填 _hair_tex 的真实发丝纹理，再用大半径柔光/暗沟塑体积。
    msk = Image.new("L", (FW, FH), 0)
    md = ImageDraw.Draw(msk)
    md.ellipse((cx - hw * 0.96, head_top + hh * 0.10, cx + hw * 0.96, chin), fill=255)
    md.ellipse((cx - hw * 0.72, head_top - hh * 0.16, cx + hw * 0.72, head_top + hh * 0.60), fill=255)
    msk = msk.filter(ImageFilter.GaussianBlur(0.7))
    head = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    bb = msk.getbbox()
    if bb:
        tex = _hair_tex(max(8, bb[2] - bb[0]), max(8, bb[3] - bb[1]),
                        lift=58.0, gain=0.88).convert("RGBA")
        head.paste(tex, (bb[0], bb[1]))
        head.putalpha(msk)
    sheen = Image.new("L", (FW, FH), 0)
    ImageDraw.Draw(sheen).ellipse((cx - hw * 0.86, head_top + hh * 0.24,
                                   cx + hw * 0.10, head_top + hh * 1.04), fill=255)
    sheen = sheen.filter(ImageFilter.GaussianBlur(hh * 0.34)).point(lambda v: int(v * 0.62))
    shl = Image.new("RGBA", (FW, FH), (138, 130, 148, 0))
    shl.putalpha(ImageChops.multiply(sheen, msk))
    head.alpha_composite(shl)
    # 偏右的大半径暗沟（区分两半头发）。细线在 160px 下会变成白划痕，必须够宽够软。
    groove = Image.new("L", (FW, FH), 0)
    ImageDraw.Draw(groove).ellipse((cx + hw * 0.08, head_top + hh * 0.16,
                                    cx + hw * 0.54, chin - hh * 0.08), fill=255)
    groove = groove.filter(ImageFilter.GaussianBlur(hh * 0.26)).point(lambda v: int(v * 0.34))
    gl = Image.new("RGBA", (FW, FH), (18, 16, 24, 0))
    gl.putalpha(ImageChops.multiply(groove, msk))
    head.alpha_composite(gl)
    rim = Image.new("L", (FW, FH), 0)
    ImageDraw.Draw(rim).arc((cx - hw * 0.96, head_top + hh * 0.10, cx + hw * 0.96, chin),
                            196, 344, fill=255, width=2)
    rim = rim.filter(ImageFilter.GaussianBlur(0.8))
    rim = ImageChops.multiply(rim, msk).point(lambda v: int(v * 0.42))
    rl = Image.new("RGBA", (FW, FH), (180, 170, 166, 0))
    rl.putalpha(rim)
    head.alpha_composite(rl)
    img.alpha_composite(head)

    # ---- 4) 发髻：复用立绘那一小块（自带银箍与高光），压进头顶不悬空 ----
    bun = portrait().crop((126, 12, 198, 58)).convert("RGBA")
    bun.putalpha(bun.split()[3].point(lambda v: 255 if v > 40 else 0))
    bwn = max(7, int(hw * 1.70))
    bhn = max(5, int(bwn * bun.size[1] / float(bun.size[0])))
    img.alpha_composite(bun.resize((bwn, bhn), Image.LANCZOS),
                        (int(cx - bwn * 0.5), int(head_top - bhn * 0.46)))


def draw_char(direction, frame, anim="walk"):
    poses = _WALK_POSES if anim == "walk" else _RUN_POSES
    pose = poses[frame % len(poses)]
    bob = pose[4]

    img = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    side = direction in ("left", "right")
    flip = direction == "left"
    up = direction == "up"

    # ---- 1) legs on their own layer ----
    legs = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    _draw_legs(legs, side, pose, anim, face=(-1 if flip else 1))

    # ---- 2) upper body; keep the mask of where it actually landed ----
    upper_layer = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    scope = _place_upper(upper_layer, side, flip, bob)

    # ---- 2.5) Live2D 式网格形变（烘焙期）----
    # 用户 m06674「这像个纸片人一样」。加这层之前上半身是刚体：四帧之间只做整体
    # 上下平移，把 dy 对齐后剩余差异 0 像素 —— 头不滞后、衣摆不甩、躯干不侧倾。
    # 在 _place_upper 之后、_trim_hem 之前做：这样衣摆轮廓是按形变后的真实落位裁的。
    dt = _WALK_DEFORM if anim == "walk" else _RUN_DEFORM
    bend, squash, head, head_rot, hem = dt[frame % len(dt)]
    y0 = PLACE_Y + bob * 2.2           # 与 _place_upper 里的落位 y 保持一致
    upper_layer = _warp_upper(upper_layer, y0, bend=bend, squash=squash,
                              head=head, head_rot=head_rot, hem=hem)
    m = Image.new("L", (FW, FH), 0)
    m.paste(upper_layer.split()[3], (0, 0))
    scope = _trim_hem(upper_layer, m)          # cloth hem edge; returns trimmed mask

    # ---- 3) legs may only show BELOW the hem line ----
    # 否则侧视压缩后裙摆盖不住大腿根，会露出一截齐平的方块（踩过）。
    ba = scope if scope.mode == "L" else scope.split()[3]
    ys = [y for y in range(FH) if ba.crop((0, y, FW, y + 1)).getbbox() is not None]
    hem_bottom = max(ys) if ys else int(FOOT_Y)
    cut = Image.new("L", (FW, FH), 0)
    ImageDraw.Draw(cut).rectangle((0, int(hem_bottom) - 5, FW, FH), fill=255)
    legs.putalpha(ImageChops.multiply(legs.split()[3], cut))

    img.alpha_composite(legs)
    img.alpha_composite(upper_layer)

    # ---- 4) back view: replace the head with real hair texture ----
    if up:
        _cover_face_for_back(img, bob)

    return img


# ---------------------------------------------------------------------------
#  出表
# ---------------------------------------------------------------------------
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


def main(argv):
    if "--preview" in argv:
        from PIL import ImageDraw

        bg = Image.new("RGB", (FW * 8, FH * 2 + 24), (236, 238, 242))
        d = ImageDraw.Draw(bg)
        for i, dirn in enumerate(DIRS):
            fr = draw_char(dirn, 0, "walk")
            big = fr.resize((FW * 2, FH * 2), Image.LANCZOS)
            bg.paste(big, (i * FW * 2, 24), big)
            d.text((i * FW * 2 + 6, 6), dirn, fill=(20, 20, 30))
        bg.save(os.path.join(APP, "_sheet_preview.png"))
        print("saved _sheet_preview.png", bg.size)
        return 0

    os.makedirs(OUT_DIR, exist_ok=True)
    s1 = build_sheet()
    s1.save(os.path.join(OUT_DIR, "player_shenqingya.png"))
    print("saved player_shenqingya.png", s1.size)
    s2 = build_run_sheet()
    s2.save(os.path.join(OUT_DIR, "player_shenqingya_run.png"))
    print("saved player_shenqingya_run.png", s2.size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
