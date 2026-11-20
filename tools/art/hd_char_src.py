# 【已停用 · 勿运行】这不是现役产线。现役是 `tools/art/hd_char_chibihead.py`
#   （立绘头 + 程序化 Q 版躯干，见 docs/DEVELOPMENT_LOG.md 第五之十二节）。
#   本文件保留仅供追溯：跑它会把 godot/assets/char/player_shenqingya*.png 覆盖成旧版。
"""【已否决 · 勿运行】Octopath 强光重绘原版像素 —— 4× 目检仍是一眼像素格。

⚠️ **现役产线是 `hd_char_chibihead.py`**（立绘上半身 + 程序化腿脚）。
本文件的 `main()` 会覆盖 `godot/assets/char/player_shenqingya*.png`，**不要直接运行**。
保留原因：它是「零风险但不够高清」这个取舍的完整记录 —— 尺寸做对了（768×960，
单帧 192×240，屏幕尺寸不变），但把 50×50 的源像素放大 19.2 倍后，屏幕上依然是一眼可见的
像素格，只是格更细。用户要的是「高清」而不是「更细的像素」。

---

主角高清精灵表 —— **零风险路线：Octopath 强光重绘原版像素**。

=== 为什么这样做（用户诉求 m01923）===
「已经有高清图片，现在要高清人物进行 2D 建模」。用户此前已明确否决过
「单纯放大」（hdq_upscale/BICUBIC）、「EPX 插值」（hd2d）、「手绘 Q 版」
（hdq_char3，「完全不一样」）。**用户拍板的是 C 方案 = Octopath 强光**
（像素网格保留 + 调色板扩档 + 青色轮廓光 + 高对比暗部，见
`tools/art/rebuild_chars.py:42` 与 `tools/art/hd2d_octopath.py` 头注释）。

本脚本 = 沿用这条已拍板的产线，只把「目标单帧尺寸」从 128x160 提到
192x240（1.5 倍像素密度），并保持设计 100% 来自原版像素
（`out_tex/sheets/TongYong/Hero_WuDang/RUN.png`）。

=== 与 rebuild_chars.py 的区别 ===
1. 目标 `FW,FH = 192,240`（原 128,160）—— 帧内像素密度 ×1.5，屏幕尺寸由
   `scripts/world/player.gd` 的 `sprite.scale = LEGACY_FRAME_H / fs.y` 抵消，
   所以**游戏里的大小完全不变**，只是更清晰。
2. 每行用**该行所有帧的并集 bbox** 裁切（而不是逐帧紧裁），保证脚底基线
   一致，走路时不上下跳。
3. 输出 768x960（4x4 行走）+ 1152x960（6x4 跑动）。
"""
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import hd2d_octopath as OCT  # noqa: E402

APP = os.path.abspath(os.path.join(HERE, "..", ".."))
SHEET = os.path.join(APP, "out_tex", "sheets", "TongYong", "Hero_WuDang", "RUN.png")
OUT_DIR = os.path.join(APP, "godot", "assets", "char")

FW, FH = 192, 240
COLS = 6
DIRS = ("down", "left", "right", "up")
# RUN.png = 4 行 x 6 列，单帧 50x50。行序用原游戏约定（rebuild_chars.py 同）：
#   0=left, 1=right, 2=down, 3=up
ROW = {"left": 0, "right": 1, "down": 2, "up": 3}
# 行走只用 4 帧，取 (0,1,3,4) 而非前 4 帧 —— RUN 6 帧是 contact/push/air 两轮，
# 截前 4 帧会以 contact 收尾，循环回第 0 帧时两次触地「顿一下」。
WALK_IDX = (0, 1, 3, 4)
MULT = 2


def load_sheet():
    im = Image.open(SHEET).convert("RGBA")
    if (im.width, im.height) != (300, 200):
        raise SystemExit("RUN.png 尺寸变了：%dx%d（期望 300x200）" % (im.size,))
    return im


def cell(sheet, row, col):
    cw, ch = sheet.width // COLS, sheet.height // 4
    return sheet.crop((col * cw, row * ch, (col + 1) * cw, (row + 1) * ch))


def union_bbox(sheet, row):
    """该行全部帧的 alpha 并集 bbox（保证脚底基线一致）。"""
    cw, ch = sheet.width // COLS, sheet.height // 4
    box = None
    for c in range(COLS):
        b = cell(sheet, row, c).getchannel("A").getbbox()
        if not b:
            continue
        if box is None:
            box = list(b)
        else:
            box[0] = min(box[0], b[0])
            box[1] = min(box[1], b[1])
            box[2] = max(box[2], b[2])
            box[3] = max(box[3], b[3])
    return tuple(box)


def render_row(sheet, direction, idxs):
    """渲染一个方向的若干帧，返回 list[Image 192x240]。"""
    row = ROW[direction]
    box = union_bbox(sheet, row)
    out = []
    for c in idxs:
        fr = cell(sheet, row, c).crop(box)
        out.append(OCT.render(fr, FW, FH, mult=MULT))
    return out


def compose(frame_map, cols):
    sheet = Image.new("RGBA", (FW * cols, FH * 4), (0, 0, 0, 0))
    for ri, d in enumerate(DIRS):
        for ci, im in enumerate(frame_map[d]):
            sheet.alpha_composite(im, (ci * FW, ri * FH))
    return sheet


def main():
    sheet = load_sheet()
    walk = {d: render_row(sheet, d, WALK_IDX) for d in DIRS}
    run = {d: render_row(sheet, d, range(COLS)) for d in DIRS}

    os.makedirs(OUT_DIR, exist_ok=True)
    w = compose(walk, 4)
    r = compose(run, COLS)
    w.save(os.path.join(OUT_DIR, "player_shenqingya.png"))
    r.save(os.path.join(OUT_DIR, "player_shenqingya_run.png"))
    print("saved player_shenqingya.png", w.size)
    print("saved player_shenqingya_run.png", r.size)


if __name__ == "__main__":
    main()
