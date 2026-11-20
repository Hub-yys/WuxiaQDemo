# 【已停用 · 勿运行】这不是现役产线。现役是 `tools/art/hd_char_chibihead.py`
#   （立绘头 + 程序化 Q 版躯干，见 docs/DEVELOPMENT_LOG.md 第五之十二节）。
#   本文件保留仅供追溯：跑它会把 godot/assets/char/player_shenqingya*.png 覆盖成旧版。
"""【已停用 · 勿运行】

用户判决：「你这个是把别人的原版抄了过来放大，我要做的是2D HD的建模」。
形象确实 100% 保真，但本质仍是把 20×31 原像素加工放大 —— 不是建模。
**现役产线是 `hd_char_chibihead.py`**（三维网格 + 自写光栅化 + 逐像素光照）。
运行本文件会把 `godot/assets/char/player_shenqingya*.png` 覆盖成描摹版。

--- 以下为原始说明 ---

主角高清化：**描摹原像素**，不是重画、也不是纯放大。

## 为什么要第三条路

前两代产线都被否决了，原因是同一个矛盾的两面：

- `hdq_upscale` / `hd_char_src.py`（Octopath 放大）→ 用户：「你这只是放大」
  「还是像素的啊」。因为源帧只有 20×31 像素，放大 5 倍后每个像素变成
  5×5 的方块，阶梯边一眼可见。
- `hd_char_hd.py`（纯矢量重画）→ 用户：「人物还变了」「跟原主角也不像啊」。
  重画必然要重新理解造型，而 20×31 的源图**信息量不足以支撑重画**：
  任何一次「我以为这里是披肩/宽袖」的判断都会偏离，叠几层之后就不是原主角了。

矛盾的本质：**要保住形象就必须保住原图的每一块色域；要去掉像素格就必须
让色域边界变成连续曲线。** 放大做不到后半句，重画做不到前半句。

## 这个脚本的做法

1. 从原作精灵表取单帧，剥掉纯黑底（四邻域 flood fill，只删与边框连通的近黑像素
   —— 不能按 RGB 阈值全局替换，否则角色自己的黑描边会被吃掉）。
2. 把整帧量化到原图的调色板（每帧实际只有二三十种颜色），得到**色域标签图**。
3. **软标签渲染**：把每个色域的掩码分别升到 `SOFT_UP` 倍画布做双三次插值，各自
   高斯模糊，然后 **argmax 取色**。阶梯被抹成平滑曲线，但色域的位置、面积、拓扑
   **一个像素都没变** —— 颜色永远来自原调色板，不会混出插值脏色。
   （为什么不「逐色域二值化再叠放」：那样每个色域都独立地带着自己的阶梯边，
   20 个色域叠起来就是 20 套互相错位的台阶，模糊只会把它们糊成脏边；
   软标签让**边界本身**变成两个色域之间的等值线，界线自然光滑，
   也不会出现「谁盖住谁」的重叠撕裂。）
4. 降回目标尺寸，最后加统一粗描边（与旧产线完全一致的那一套）。

换句话说：**形状来自原图，边缘来自插值。** 这正是「描摹」与「重画」的分界。

## 输出契约（与 `godot/tests/verify_player_sheet.gd` 的 53 项断言对齐）

    godot/assets/char/player_shenqingya.png      768×960   4 列 × 4 行
    godot/assets/char/player_shenqingya_run.png 1152×960   6 列 × 4 行
    行序 down / left / right / up；帧底不烘焙地面阴影

跑法：

    python tools/art/hd_char_trace.py            # 出双表
    python tools/art/hd_char_trace.py --preview  # 只出 _trace_preview.png
"""

import os
import numpy as np
from collections import deque
from PIL import Image, ImageDraw, ImageFilter

APP = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SHEET = os.path.join(APP, "out_tex", "sheets", "TongYong", "Hero_WuDang", "RUN.png")
OUT_DIR = os.path.join(APP, "godot", "assets", "char")
PREVIEW = os.path.join(APP, "_trace_preview.png")

FW, FH = 192, 240          # 单帧画布（与现有产线一致）
COLS, ROWS = 4, 4          # 行走表 4 列（原作 RUN 是 6 列，取前 4 帧）
RUN_COLS = 6
DIRS = ("down", "left", "right", "up")
ROW_OF = {"left": 0, "right": 1, "down": 2, "up": 3}
# 原作 RUN 每行 6 帧是 contact/push/air 两轮循环，取 0/1/3/4 才是一步
WALK_IDX = (0, 1, 3, 4)
RUN_IDX = (0, 1, 2, 3, 4, 5)

CELL = 50                  # 原作单帧格子
SRC_FILL = 0.94            # 内容高度占画布比例（与旧产线一致）
BOTTOM_PAD = 0.03
OUTLINE = 3                # 粗描边半径（屏幕 160px 下约 1px）
OUTLINE_COLOR = (56, 50, 62)
OUTLINE_STRENGTH = 0.90
EDGE_SHARP = 8.0           # 边缘锐度：越大越硬（1/EDGE_SHARP 是过渡带宽度）

# ---- 抗阶梯（本节是「不模糊」与「不重画」之间的唯一出路）-------------------
# 源图 20×31，放大 5 倍后每个源像素 = 5×5 方块，方块的直角边就是「像素格」。
# 光是插值抹不掉它 —— 因为源图形的**边本身就是阶梯**（插值只会把阶梯糊成斜坡）。
# 这里用「遮罩曲率流」：把每个色域的掩码升到 UP 倍画布，反复
# 「高斯模糊 → 用 0.5 重新二值化」，等价于让边界沿曲率法向缓慢收缩，
# 台阶被吃掉、拐角被抹圆，但色域的**位置与面积几乎不变**（没有重新设计）。
PALETTE_MERGE = 34.0       # 调色板合并阈值：源帧 33 色 → 约 20 色（去掉抖动噪点）
SOFT_UP = 8                # 软标签工作倍率
SOFT_BLUR = 5.0           # 软标签高斯半径（在 SOFT_UP 画布上）—— 决定边缘圆润程度
SOFT_ALPHA_BLUR = 1.1      # 轮廓 alpha 的额外平滑（目标尺寸上的 px）


# --------------------------------------------------------------------------
# 1) 取帧 + 剥黑底
# --------------------------------------------------------------------------
def load_sheet():
    im = Image.open(SHEET).convert("RGBA")
    assert im.size == (CELL * 6, CELL * 4), "原作精灵表尺寸变了：%s" % (im.size,)
    return im


def strip_black_bg(im, tol=45):
    """只删**与边框连通**的近黑像素 —— 全局阈值替换会吃掉角色自己的黑描边。"""
    a = np.asarray(im).astype(np.int16)
    near_black = (a[:, :, 0] < tol) & (a[:, :, 1] < tol) & (a[:, :, 2] < tol)
    h, w = near_black.shape
    seen = np.zeros_like(near_black)
    dq = deque()
    for x in range(w):
        for y in (0, h - 1):
            if near_black[y, x] and not seen[y, x]:
                seen[y, x] = True
                dq.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if near_black[y, x] and not seen[y, x]:
                seen[y, x] = True
                dq.append((y, x))
    while dq:
        y, x = dq.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and near_black[ny, nx] and not seen[ny, nx]:
                seen[ny, nx] = True
                dq.append((ny, nx))
    a[:, :, 3] = np.where(seen, 0, a[:, :, 3])
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


def cell(sheet, row, idx):
    return despeckle(strip_black_bg(
        sheet.crop((idx * CELL, row * CELL, (idx + 1) * CELL, (row + 1) * CELL))))


def despeckle(im, min_px=4):
    """删掉面积小于 `min_px` 的孤立不透明块（8 邻域连通）。

    原图 20×31 里本来就有零星 1~2 px 的杂点（描边外的抖动像素、头发尖掉下来的孤点）。
    在原尺寸下它们只有 1 个像素、肉眼当成噪点忽略掉；但放大 5 倍后每一点都变成
    5×5 的实心方块，飘在头旁边就是一块「脏斑」。这是唯一允许改动原图内容的地方 ——
    去掉的不是设计，是源图自己的采样噪声。
    """
    a = np.asarray(im).copy()
    solid = a[:, :, 3] > 40
    h, w = solid.shape
    seen = np.zeros_like(solid)
    n8 = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))
    for sy in range(h):
        for sx in range(w):
            if not solid[sy, sx] or seen[sy, sx]:
                continue
            comp = [(sy, sx)]
            seen[sy, sx] = True
            dq = deque([(sy, sx)])
            while dq:
                y, x = dq.popleft()
                for dy, dx in n8:
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < h and 0 <= nx < w and solid[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        comp.append((ny, nx))
                        dq.append((ny, nx))
            if len(comp) < min_px:
                for y, x in comp:
                    a[y, x, 3] = 0
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


def frame_bbox(im):
    return im.split()[3].getbbox()


# --------------------------------------------------------------------------
# 2) 色域分解
# --------------------------------------------------------------------------
def palette_of(im, alpha_min=40):
    a = np.asarray(im).astype(np.int16)
    px = a[a[:, :, 3] > alpha_min][:, :3]
    if not len(px):
        return np.zeros((0, 3), np.int16)
    raw = np.unique(px, axis=0)
    # 合并相近色：源帧里同一块布上有好几档只差几点的颜色（抖动/抗锯齿残留），
    # 不合并的话每个色域都只有十几个像素，曲率流会把它们抹没或抹成孤岛。
    keep = []
    for c in raw:
        if all(((c.astype(int) - k.astype(int)) ** 2).sum() > PALETTE_MERGE ** 2
               for k in keep):
            keep.append(c)
    return np.array(keep, dtype=np.int16)


def label_map(im, pal, alpha_min=40):
    """把每个不透明像素映射到调色板里最近的一格；透明像素标 -1。"""
    a = np.asarray(im).astype(np.int16)
    h, w = a.shape[:2]
    lab = np.full((h, w), -1, np.int32)
    mask = a[:, :, 3] > alpha_min
    if not mask.any() or not len(pal):
        return lab
    rgb = a[mask][:, :3].astype(np.int32)
    d = ((rgb[:, None, :] - pal[None, :, :].astype(np.int32)) ** 2).sum(2)
    lab[mask] = d.argmin(1)
    return lab


# --------------------------------------------------------------------------
# 3) 单色域 → 平滑形状（升采样 + smoothstep 重新二值化）
# --------------------------------------------------------------------------
def region_mask(lab, k, src_size, dst_size):
    """兼容保留：单色域软标签（正式渲染走 `render_frame` 里的整体软标签）。"""
    m = (lab == k).astype(np.float32) * 255.0
    hi = Image.fromarray(m.astype(np.uint8), "L").resize(
        (dst_size[0] * SOFT_UP, dst_size[1] * SOFT_UP), Image.BICUBIC)
    hi = hi.filter(ImageFilter.GaussianBlur(SOFT_BLUR))
    return hi.resize(dst_size, Image.LANCZOS)


def soft_render(lab, pal, dst_size):
    """★ 软标签渲染：所有色域一起升采样 → 各自高斯模糊 → argmax 取色。

    为什么用 argmax 而不是「逐个色域二值化再叠放」：
    逐色域各自二值化时，每个色域的边界都独立地变成自己的阶梯，
    20 个色域叠起来就是 20 套互相错位的台阶 —— 模糊只能把它们糊成脏边。
    软标签让**边界本身**变成两个色域之间的等值线，界线自然光滑，
    而且永远不会有「谁盖住谁」的重叠撕裂。
    """
    K = len(pal)
    dw, dh = dst_size
    W2, H2 = dw * SOFT_UP, dh * SOFT_UP
    stack = np.zeros((K, H2, W2), np.float32)
    for k in range(K):
        m = Image.fromarray(((lab == k).astype(np.float32) * 255.0).astype(np.uint8), "L")
        stack[k] = np.asarray(m.resize((W2, H2), Image.BICUBIC)).astype(np.float32) / 255.0
    for k in range(K):
        stack[k] = np.asarray(
            Image.fromarray((stack[k] * 255.0).astype(np.uint8), "L")
            .filter(ImageFilter.GaussianBlur(SOFT_BLUR))).astype(np.float32) / 255.0
    idx = stack.argmax(0).astype(np.int32)
    rgb = pal[np.clip(idx, 0, K - 1)].astype(np.uint8)
    out = Image.fromarray(rgb, "RGB").convert("RGBA")
    # alpha：不透明区域整体升采样，再稍微平滑（保留粗描边用的硬边轮廓）
    a0 = Image.fromarray(((lab >= 0).astype(np.float32) * 255.0).astype(np.uint8), "L")
    a = a0.resize((W2, H2), Image.BICUBIC)
    out.putalpha(a)
    out = out.resize(dst_size, Image.LANCZOS)
    a = out.split()[3].filter(ImageFilter.GaussianBlur(SOFT_ALPHA_BLUR))
    out.putalpha(a)
    return out


def render_frame(im, target_h=FH, fill=SRC_FILL, pad=BOTTOM_PAD):
    """把一帧原作像素渲染成「描摹版」的高清帧（RGBA，返回 FW×FH 画布）。"""
    bb = frame_bbox(im)
    src = im.crop(bb)
    sw, sh = src.size
    # 目标内容高度
    content_h = int(round(target_h * fill))
    k = content_h / float(sh)
    content_w = max(1, int(round(sw * k)))
    dw, dh = content_w, content_h

    pal = palette_of(src)
    lab = label_map(src, pal)
    if not len(pal):
        return Image.new("RGBA", (FW, FH), (0, 0, 0, 0))

    # 面积从大到小叠放：大色块在下，小细节在上
    out = soft_render(lab, pal, (dw, dh))

    # 统一粗描边（与原产线同一套参数，保证四向粗细一致）
    out = thick_outline(out)

    # 贴到帧画布：水平居中，底部留 BOTTOM_PAD
    canvas = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    x = (FW - dw) // 2
    y = FH - dh - int(round(FH * pad))
    canvas.alpha_composite(out, (max(0, x), max(0, y)))
    return canvas


def thick_outline(img, grow=OUTLINE, color=OUTLINE_COLOR, strength=OUTLINE_STRENGTH):
    a = img.split()[3]
    ring = a.filter(ImageFilter.MaxFilter(grow * 2 + 1))
    ring = np.asarray(ring).astype(np.float32)
    a0 = np.asarray(a).astype(np.float32)
    ring = np.clip(ring - a0, 0, 255) / 255.0 * strength
    ink = np.zeros((img.size[1], img.size[0], 4), np.float32)
    ink[:, :, 0], ink[:, :, 1], ink[:, :, 2] = color
    ink[:, :, 3] = ring * 255.0
    ink = Image.fromarray(np.clip(ink, 0, 255).astype(np.uint8), "RGBA")
    return Image.alpha_composite(ink, img)


# --------------------------------------------------------------------------
# 4) 出表
# --------------------------------------------------------------------------
def build_sheet(sheet=None):
    sheet = sheet or load_sheet()
    out = Image.new("RGBA", (FW * COLS, FH * ROWS), (0, 0, 0, 0))
    for ri, d in enumerate(DIRS):
        row = ROW_OF[d]
        for ci in range(COLS):
            fr = render_frame(cell(sheet, row, WALK_IDX[ci]))
            out.alpha_composite(fr, (ci * FW, ri * FH))
    return out


def build_run_sheet(sheet=None):
    sheet = sheet or load_sheet()
    out = Image.new("RGBA", (FW * RUN_COLS, FH * ROWS), (0, 0, 0, 0))
    for ri, d in enumerate(DIRS):
        row = ROW_OF[d]
        for ci in range(RUN_COLS):
            fr = render_frame(cell(sheet, row, RUN_IDX[ci]))
            out.alpha_composite(fr, (ci * FW, ri * FH))
    return out


def preview(sheet=None, scale=3):
    sheet = sheet or load_sheet()
    frames = []
    for d in DIRS:
        row = ROW_OF[d]
        frames.append([render_frame(cell(sheet, row, WALK_IDX[i])) for i in range(COLS)])
    W = COLS * FW * scale + (COLS + 1) * 6
    H = ROWS * FH * scale + (ROWS + 1) * 6
    canvas = Image.new("RGBA", (W, H), (246, 246, 248, 255))
    for ri in range(ROWS):
        for ci in range(COLS):
            f = frames[ri][ci].resize((FW * scale, FH * scale), Image.LANCZOS)
            canvas.alpha_composite(f, (6 + ci * (FW * scale + 6), 6 + ri * (FH * scale + 6)))
    return canvas


def main(argv=None):
    import sys
    argv = list(sys.argv[1:] if argv is None else argv)
    sheet = load_sheet()
    if "--preview" in argv:
        p = preview(sheet)
        p.save(PREVIEW)
        print("saved", PREVIEW, p.size)
        return
    os.makedirs(OUT_DIR, exist_ok=True)
    s1 = build_sheet(sheet)
    s1.save(os.path.join(OUT_DIR, "player_shenqingya.png"))
    print("saved player_shenqingya.png", s1.size)
    s2 = build_run_sheet(sheet)
    s2.save(os.path.join(OUT_DIR, "player_shenqingya_run.png"))
    print("saved player_shenqingya_run.png", s2.size)


if __name__ == "__main__":
    main()
