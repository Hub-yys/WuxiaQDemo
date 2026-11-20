# 【已停用 · 勿运行】这不是现役产线。现役是 `tools/art/hd_char_chibihead.py`
#   （立绘头 + 程序化 Q 版躯干，见 docs/DEVELOPMENT_LOG.md 第五之十二节）。
#   本文件保留仅供追溯：跑它会把 godot/assets/char/player_shenqingya*.png 覆盖成旧版。
# 【已否决 · 勿运行】六变体对照产线（基于 hd_char_chibi）
# 用户判决原话：「多出几版让我选」之后仍然全部否决。
# ★ 现役产线是 `hd_char_chibihead.py`。

"""主角 Q 版建模的**变体对照表**：一次出多版，让用户挑。

为什么要有这个文件
------------------
用户上一轮的原话是「你这个做的太抽象了，参考 dsh-pet 插件做的大肥鱼 2D 模型」，
我照做之后又收到：「你这 2D 建模还是不行啊，**人物还变了**，你能不能多出几版让我选」。

「人物还变了」是真的错了：我照着大肥鱼把头发改成了**蓝色**，而沈青崖是
**黑发 + 银发箍的高马尾**；脸也从立绘重画成了通用动漫脸。等于用参考素材的
调性把角色的识别特征冲掉了。所以下面所有变体，**发色一律是黑/深蓝黑**，
银箍保留，只有「头身比 / 脸怎么来 / 头发怎么来」这三条在变。

三条正交的轴
------------
1. **头身比**：`head_h / total_h`。大肥鱼是 2 头身，立绘是 3.4 头身，
   折中值通常最不违和（既不"抽象"，也不"成年人塞进小身体"）。
2. **脸从哪来**：程序化 Q 版脸（`_chibi_face`，可爱但会改掉五官）vs
   立绘原脸（保真，但在小尺寸下偏写实）。
3. **头发从哪来**：程序化发团（干净，但丢发丝）vs 立绘发丝（保真，但会变成
   横向条纹）。

用法
----
    python tools/art/hd_char_variants.py          # 出 _variants.png 对照表
    python tools/art/hd_char_variants.py --pick B # 按某个变体的参数出双表

不改 `hd_char_chibi.py`：全部通过改模块级常量 + 猴补丁实现，所以主产线不受影响。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PIL import Image, ImageDraw, ImageFont

_FONT_CANDIDATES = (
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
)


def _font(size=14):
    """中文必须显式给字体文件，PIL 默认位图字体只有 ASCII（会显示成方块）。"""
    for p in _FONT_CANDIDATES:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()

import hd_char_chibi as M

OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

# 黑发：立绘的头发是接近 #211F27 的冷黑，"深蓝黑" 只比它低饱和一点点，
# 既保住"黑发"的识别，又不会像纯黑那样在 160px 下糊成一块。
HAIR_BLACK = dict(hair=(52, 50, 66), hair_d=(24, 23, 33), hair_l=(118, 118, 142),
                  bun=(62, 60, 76), bun_d=(28, 27, 38), bun_l=(126, 126, 148))
HAIR_BLACK_BLUE = dict(hair=(58, 64, 88), hair_d=(26, 29, 42), hair_l=(126, 138, 172),
                       bun=(68, 74, 98), bun_d=(30, 33, 46), bun_l=(134, 146, 180))
HAIR_NAVY = dict(hair=(62, 72, 118), hair_d=(30, 32, 60), hair_l=(124, 150, 206),
                 bun=(74, 92, 152), bun_d=(38, 46, 92), bun_l=(138, 158, 210))

# 每个变体：key → (显示名, 说明, 参数)
#
# 全部六版都必须是**能用的**（早期版本里 B=立绘脸、E=立绘发丝 两版是明确的
# 破相结果，放在选择表里只是噪音，已删）：
#   - 立绘写实脸在 160px 下五官挤成一团横纹；
#   - 立绘发丝横向拉伸后变成草垛纹理。
# 所以「脸怎么来 / 头发怎么来」这两条轴已经被证明只有一种答案（都程序化重画），
# 真正还能让用户挑的是**比例与胖瘦**这条轴，以及发色深浅。
VARIANTS = {
    "A": ("A 二头身·标准", "推荐：大头 Q 版，身体略瘦，最像参考图", dict(
        head_h=120.0, total_h=188.0, head_hw=82.0, leg=20.0,
        face_w=0.55, body_w=1.00,
        chibi_face=True, recolor_hair=True, **HAIR_BLACK)),
    "B": ("B 二头身·圆胖", "头一样大，身体更宽，更圆润可爱", dict(
        head_h=120.0, total_h=184.0, head_hw=82.0, leg=18.0,
        face_w=0.55, body_w=1.22,
        chibi_face=True, recolor_hair=True, **HAIR_BLACK)),
    "C": ("C 二点四头身·折中", "头略小、身体略长，没那么娃娃气", dict(
        head_h=104.0, total_h=204.0, head_hw=72.0, leg=16.0,
        face_w=0.55, body_w=1.06,
        chibi_face=True, recolor_hair=True, **HAIR_BLACK)),
    "D": ("D 二点八成头·偏写实", "最接近原立绘比例，Q 味最淡", dict(
        head_h=92.0, total_h=214.0, head_hw=64.0, leg=12.0,
        face_w=0.56, body_w=1.10,
        chibi_face=True, recolor_hair=True, **HAIR_BLACK)),
    "E": ("E 二头身·小脸大发", "脸更小、头发占比更大，最接近大肥鱼那张", dict(
        head_h=120.0, total_h=188.0, head_hw=82.0, leg=20.0,
        face_w=0.47, body_w=1.08,
        chibi_face=True, recolor_hair=True, **HAIR_BLACK)),
    "F": ("F 二头身·深蓝发", "同样版型，发色偏深蓝（对照）", dict(
        head_h=120.0, total_h=188.0, head_hw=82.0, leg=20.0,
        face_w=0.55, body_w=1.00,
        chibi_face=True, recolor_hair=True, **HAIR_NAVY)),
}


def apply(v):
    """把变体参数写进 `hd_char_chibi` 的模块级常量，并清掉缓存。"""
    M._por = None
    M._chibi = None
    M.C_HEAD_TOP = 24.0
    M.C_HEAD_H = v["head_h"]
    M.C_TOTAL_H = v["total_h"]
    M.C_HEAD_HW = v["head_hw"]
    M.C_NECK_Y = M.C_HEAD_TOP + M.C_HEAD_H
    M.C_FOOT_Y = M.C_HEAD_TOP + M.C_TOTAL_H + v["leg"]
    # 形变锚点是从上面几个常量推出来的，必须一起重算（否则形变支点错位）
    M.U_CHIN = M.C_HEAD_TOP + M.C_HEAD_H
    M.U_NECK = M.U_CHIN - 16.0
    M.U_WAIST = M.C_HEAD_TOP + M.C_TOTAL_H * 0.80
    M.U_HEM = M.C_HEAD_TOP + M.C_TOTAL_H
    M.U_TOP = M.C_HEAD_TOP
    M.C_HAIR = v["hair"]
    M.C_HAIR_D = v["hair_d"]
    M.C_HAIR_L = v["hair_l"]
    M.C_BUN = v["bun"]
    M.C_BUN_D = v["bun_d"]
    M.C_BUN_L = v["bun_l"]
    # 脸宽比例的默认值是 0.55（`.face_w` 不参与），它是「脸小、发量大」的唯一旋钮
    M.C_FACE_W_RATIO = v.get("face_w", 0.55)
    # 身体胖瘦：`_half_profile` 是纯函数，直接包一层按比例放大半宽。
    # 上限必须留在「衣摆仍窄于头」之内，否则会退回「蘑菇」（大头架粗身）。
    #
    # ★ 量纲坑（曾把整个身体画成空壳，`_chibi_body()` 只剩 1488 个不透明像素）：
    #   `_half_profile()` 的返回值**已经是像素量纲**（内部 `* FW * 0.5`，最大 0.76*96≈73px），
    #   不是设计稿里的「FW/2 归一化系数」。所以上限也必须写成像素：
    #   `0.92 * C_HEAD_HW` ≈ 75px（头半宽 82px），而不是再除一次 `FW*0.5`
    #   —— 除完只剩 0.84，`min(73*bw, 0.84)` 恒等于 0.84，`poly_body()` 采样出的是
    #   几乎零面积的轮廓，白袍/腰带/裙摆全部画不出来。
    bw = v.get("body_w", 1.0)
    cap = 0.92 * M.C_HEAD_HW
    def _profile(y_dst, _bw=bw, _cap=cap):
        return min(_orig_half_profile(y_dst) * _bw, _cap)
    M._half_profile = _profile
    # 两条猴补丁：关掉 Q 版脸 / 关掉头发重染色
    M._chibi_face = _orig_chibi_face if v["chibi_face"] else (lambda img, y, side=False,
                                                              hair_msk=None: img)
    M._recolor_hair = _orig_recolor_hair if v["recolor_hair"] else (lambda img: img)


_orig_chibi_face = M._chibi_face
_orig_recolor_hair = M._recolor_hair
_orig_half_profile = M._half_profile


def frame(direction, f=0, anim="walk"):
    return M.draw_char(direction, f, anim)


def real160(im):
    """缩到游戏里真实的显示尺寸：帧高 240 × k(0.6667) = 160。"""
    return im.resize((int(round(im.width * 160.0 / M.FH)), 160), Image.LANCZOS)


def build_sheet():
    dirs = ("down", "left", "right", "up")
    # 每格的真实宽高按 160 帧高算：192/240*160 = 128，留 12px 边距
    cw, ch = 128, 160
    hdr = 34
    label_w = 236
    rows = len(VARIANTS)
    W = label_w + cw * len(dirs) + 16
    H = hdr + rows * (ch + 46)
    board = Image.new("RGBA", (W, H), (247, 247, 250, 255))
    d = ImageDraw.Draw(board)
    f14, f12 = _font(14), _font(12)
    d.text((8, 8), "主角 Q 版变体对照 —— 每格 = 游戏内真实显示尺寸（帧高 160px）",
           fill=(20, 20, 26), font=f14)

    for r, (key, (name, note, v)) in enumerate(VARIANTS.items()):
        apply(v)
        y = hdr + r * (ch + 46)
        for c, dn in enumerate(dirs):
            im = real160(frame(dn, 0))
            board.alpha_composite(im, (label_w + c * cw + (cw - im.width) // 2, y + 4))
        d.text((8, y + 6), name, fill=(20, 20, 26), font=f14)
        d.text((8, y + 26), note, fill=(90, 90, 100), font=f12)
        d.text((8, y + 44), "head=%d total=%d" % (v["head_h"], v["total_h"]),
               fill=(150, 150, 160), font=f12)
        d.line([(0, y + ch + 40), (W, y + ch + 40)], fill=(225, 225, 232))

    p = os.path.join(OUT, "_variants.png")
    board.convert("RGB").save(p, quality=95)
    print("saved", p, board.size)
    return p


def build_zoom():
    """2 倍特写（真实 160px 显示尺寸的 2 倍），方便看五官与头发细节。"""
    dirs = ("down", "left", "up")
    cw, ch = 128 * 2, 160 * 2
    label_w = 236
    rows = len(VARIANTS)
    W = label_w + cw * len(dirs) + 12
    H = rows * (ch + 14) + 34
    board = Image.new("RGBA", (W, H), (247, 247, 250, 255))
    d = ImageDraw.Draw(board)
    f14, f12 = _font(14), _font(12)
    d.text((8, 8), "变体特写（游戏内显示尺寸的 2 倍，看细节用）", fill=(20, 20, 26), font=f14)
    for r, (key, (name, note, v)) in enumerate(VARIANTS.items()):
        apply(v)
        y = 30 + r * (ch + 14)
        for c, dn in enumerate(dirs):
            im = real160(frame(dn, 0)).resize((cw, ch), Image.LANCZOS)
            board.alpha_composite(im, (label_w + c * cw, y))
        d.text((8, y + 10), name, fill=(20, 20, 26), font=f14)
        d.text((8, y + 32), note, fill=(90, 90, 100), font=f12)
        d.line([(0, y + ch + 6), (W, y + ch + 6)], fill=(225, 225, 232))
    p = os.path.join(OUT, "_variants_zoom.png")
    board.convert("RGB").save(p, quality=95)
    print("saved", p, board.size)
    return p


def build_picked(key):
    # 直接把双表写进 assets —— 不能调 M.main()，它会先跑 --preview 分支的判断
    # 并且用主产线的默认常量重画一遍，选中的变体就白选了。
    v = VARIANTS[key][2]
    apply(v)
    os.makedirs(M.OUT_DIR, exist_ok=True)
    s1 = M.build_sheet()
    s1.save(os.path.join(M.OUT_DIR, "player_shenqingya.png"))
    s2 = M.build_run_sheet()
    s2.save(os.path.join(M.OUT_DIR, "player_shenqingya_run.png"))
    print("picked", key, VARIANTS[key][0], s1.size, s2.size)


if __name__ == "__main__":
    if "--pick" in sys.argv:
        build_picked(sys.argv[sys.argv.index("--pick") + 1].upper())
    else:
        build_sheet()
        build_zoom()
