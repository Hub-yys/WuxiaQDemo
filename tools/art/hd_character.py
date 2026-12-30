# -*- coding: utf-8 -*-
"""HD 立绘 → 游戏资源（抠图 / 去水印 / 切帧 / 拼表 / 出立绘）。

输入是 ImageGen 生成的洋红底原图（1024×1536 人物 / 1024×1024 野兽 /
1792×1024 四帧行走序列），输出两类资源：

* **单帧精灵**（NPC / 敌人）：`*_hd_single.png`，4:5 单元格 320×400，
  人物底边贴齐单元格底边。引擎里按「单元格高 → 160px 屏高」缩放。
* **立绘**（对话框头像）：`*_hd.png`，4:5，取人物上半身。

主角另有一张 **4×4 行走表**（1024×1280，行序 down/left/right/up）和一张
**4×4 待机表**（每行是同一张站姿，重复 4 次，纯粹为了凑齐切帧契约）。

关键处理：
  1. 洋红抠图 + 去边（洋红残边会把白衣服染成粉边）
  2. 只保留最大连通域 —— 顺带干掉右下角的「AI生成」水印
  3. 行走帧按「脚底贴齐 + 头部锚点居中」摆放，四个方向统一缩放，
     这样换成动画时人不会左右滑、也不会忽大忽小
"""
import argparse
import os

import numpy as np
from PIL import Image

CELL_W, CELL_H = 320, 400          # 单帧精灵单元格
SHEET_CELL_W, SHEET_CELL_H = 256, 320
SHEET_W, SHEET_H = SHEET_CELL_W * 4, SHEET_CELL_H * 4
SPAN = 300                          # 行走表里人物的最大身高（像素）
BASE_Y = SHEET_CELL_H - 2           # 脚底基线
PORTRAIT_W, PORTRAIT_H = 640, 800


# ── 抠图 ─────────────────────────────────────────────────────────────
def key_magenta(im, tol=90):
    """洋红底抠图。

    容差必须收紧：红衣服（r 高 g 低 b 低）和洋红底只差在蓝通道上，
    tol=110 时红外套会被咬出一片破洞。判据改成两条：
      1) 与四角背景色足够接近；
      2) 或者「洋红度」= min(r, b) - g 很高且蓝通道不低 —— 红色衣服
         的 min(r,b) 是 b，洋红度接近 0，不会被误伤。
    """
    a = np.asarray(im.convert("RGB")).astype(np.int16)
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    h, w = a.shape[0], a.shape[1]
    corners = np.array([a[2, 2], a[2, w - 3], a[h - 3, 2], a[h - 3, w - 3]])
    bgc = np.median(corners, axis=0)
    bg = np.abs(a - bgc[None, None, :]).sum(axis=2) < tol
    bg |= (np.minimum(r, b) - g > 60) & (b > 100)
    return Image.fromarray(
        np.dstack([a.astype(np.uint8), np.where(bg, 0, 255).astype(np.uint8)]),
        "RGBA")


def despeckle(im, passes=4):
    """杀掉残留的洋红描边（抠图后边缘一圈粉边）。"""
    a = np.asarray(im).copy()
    for _ in range(passes):
        r = a[:, :, 0].astype(np.int16)
        g = a[:, :, 1].astype(np.int16)
        b = a[:, :, 2].astype(np.int16)
        mag = (r > 110) & (g < 105) & (b > 80) & (r - g > 45) & (b - g > 15)
        op = a[:, :, 3] > 40
        edge = np.zeros_like(op)
        edge[1:, :] |= ~op[:-1, :]
        edge[:-1, :] |= ~op[1:, :]
        edge[:, 1:] |= ~op[:, :-1]
        edge[:, :-1] |= ~op[:, 1:]
        kill = mag & op & edge
        if not kill.any():
            break
        a[kill, 3] = 0
    return Image.fromarray(a, "RGBA")


def despill_edges(im, iters=2):
    """边缘像素若偏洋红，把绿通道抬到红蓝均值（去色溢，不动内部颜色）。"""
    a = np.asarray(im).copy()
    for _ in range(iters):
        al = a[:, :, 3]
        op = al > 40
        edge = np.zeros_like(op)
        edge[1:, :] |= ~op[:-1, :]
        edge[:-1, :] |= ~op[1:, :]
        edge[:, 1:] |= ~op[:, :-1]
        edge[:, :-1] |= ~op[:, 1:]
        edge &= op
        r = a[:, :, 0].astype(np.int16)
        g = a[:, :, 1].astype(np.int16)
        b = a[:, :, 2].astype(np.int16)
        spill = edge & (np.minimum(r, b) - g > 25)
        if not spill.any():
            break
        fixed = np.maximum(g, ((r + b) // 2).astype(np.int16))
        a[:, :, 1] = np.where(spill, fixed, g).astype(np.uint8)
        # 再把被污染的边缘往里缩一像素，下一轮继续修
        a[edge, 3] = 0
        a[spill, 3] = 0
    return Image.fromarray(a, "RGBA")


def keep_largest(im, thr=40):
    """只保留最大连通域：去掉水印字、飞溅色块。"""
    a = np.asarray(im).copy()
    m = a[:, :, 3] > thr
    h, w = m.shape
    seen = np.zeros_like(m)
    best = []
    ys, xs = np.nonzero(m)
    for y0, x0 in zip(ys.tolist(), xs.tolist()):
        if seen[y0, x0]:
            continue
        stack = [(y0, x0)]
        seen[y0, x0] = True
        comp = []
        while stack:
            cy, cx = stack.pop()
            comp.append((cy, cx))
            if cy > 0 and m[cy - 1, cx] and not seen[cy - 1, cx]:
                seen[cy - 1, cx] = True
                stack.append((cy - 1, cx))
            if cy < h - 1 and m[cy + 1, cx] and not seen[cy + 1, cx]:
                seen[cy + 1, cx] = True
                stack.append((cy + 1, cx))
            if cx > 0 and m[cy, cx - 1] and not seen[cy, cx - 1]:
                seen[cy, cx - 1] = True
                stack.append((cy, cx - 1))
            if cx < w - 1 and m[cy, cx + 1] and not seen[cy, cx + 1]:
                seen[cy, cx + 1] = True
                stack.append((cy, cx + 1))
        if len(comp) > len(best):
            best = comp
    out = np.zeros_like(a)
    if best:
        yy = np.array([p[0] for p in best])
        xx = np.array([p[1] for p in best])
        out[yy, xx] = a[yy, xx]
    return Image.fromarray(out, "RGBA")


def harden(im):
    """把半透明边收硬一点：缩小到 0.4 倍后毛边会变成脏边。"""
    a = np.asarray(im).copy()
    al = a[:, :, 3].astype(np.float32)
    al = np.clip((al - 70.0) * (255.0 / 140.0), 0, 255)
    a[:, :, 3] = al.astype(np.uint8)
    return Image.fromarray(a, "RGBA")


def clean(src, keep_one=True):
    """keep_one=False：多图形排成一行时不能只留最大连通域（会把其余三帧删掉）。"""
    im = key_magenta(src)
    im = despeckle(im)
    if keep_one:
        im = keep_largest(im)
    im = despill_edges(im)
    if keep_one:
        im = keep_largest(im)
    return harden(im)


# ── 几何 ─────────────────────────────────────────────────────────────
def bbox(im, thr=40):
    a = np.asarray(im)[:, :, 3] > thr
    ys, xs = np.nonzero(a)
    if len(ys) == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


def head_anchor_x(im, bb):
    """头部锚点：取人物最上面 15% 那一段的水平重心。

    比「包围盒中心」稳：迈步时前后脚会把包围盒拉宽，中心会跟着晃，
    而头顶始终在骨盆正上方。
    """
    x0, y0, x1, y1 = bb
    hh = max(4, int((y1 - y0 + 1) * 0.15))
    a = np.asarray(im)[y0:y0 + hh, x0:x1 + 1, 3] > 40
    cols = a.sum(axis=0).astype(np.float32)
    tot = float(cols.sum())
    if tot <= 0:
        return (x0 + x1) * 0.5
    return x0 + float((cols * np.arange(len(cols))).sum() / tot)


def split_row(im, expect=4):
    """把一整行切成 expect 个图形，返回 [(x0, x1)]（含端点）。

    先按包围盒等分猜出分界位置，再在每个分界附近找「列像素和最低」的那一列
    作为真正的切点 —— 侧身迈步时前后脚会把相邻两帧挤到一起，中间没有完全
    空白的列，只能切在最薄的地方。
    """
    a = np.asarray(im)[:, :, 3] > 40
    cs = a.sum(axis=0).astype(np.float32)
    sm = np.convolve(cs, np.ones(9) / 9.0, mode="same")
    nz = np.nonzero(sm > 1)[0]
    if len(nz) == 0:
        return []
    x_min, x_max = int(nz[0]), int(nz[-1])
    span = x_max - x_min + 1
    cuts = []
    for i in range(1, expect):
        cx = x_min + span * i / float(expect)
        half = int(span / float(expect) * 0.22)
        lo = max(x_min + 1, int(cx) - half)
        hi = min(x_max - 1, int(cx) + half)
        if hi <= lo:
            cuts.append(int(cx))
            continue
        cuts.append(lo + int(np.argmin(sm[lo:hi])))
    edges = [x_min] + cuts + [x_max]
    return [(edges[i], edges[i + 1]) for i in range(expect)]


def place(im, cell_w, cell_h, scale, base_y, anchor_x):
    """把整图缩放 scale 后放进单元格：锚点对到单元格中线，脚底贴 base_y。"""
    bb = bbox(im)
    if bb is None:
        return Image.new("RGBA", (cell_w, cell_h), (0, 0, 0, 0))
    nw = max(1, int(round(im.width * scale)))
    nh = max(1, int(round(im.height * scale)))
    small = im.resize((nw, nh), Image.LANCZOS)
    sbb = bbox(small)
    ax = head_anchor_x(small, sbb) if anchor_x else (sbb[0] + sbb[2]) * 0.5
    dx = int(round(cell_w * 0.5 - ax))
    dy = int(round(base_y - (sbb[3] + 1)))
    out = Image.new("RGBA", (cell_w, cell_h), (0, 0, 0, 0))
    out.alpha_composite(small, (dx, dy))
    return out


def fit_cell(im, cell_w=CELL_W, cell_h=CELL_H, max_w=None, max_h=None):
    """单帧精灵：等比缩放到单元格内，水平居中、脚底贴底。"""
    bb = bbox(im)
    if bb is None:
        return Image.new("RGBA", (cell_w, cell_h), (0, 0, 0, 0))
    crop = im.crop(bb)
    max_w = max_w or cell_w - 16
    max_h = max_h or cell_h - 24
    s = min(max_w / crop.width, max_h / crop.height)
    nw, nh = max(1, int(round(crop.width * s))), max(1, int(round(crop.height * s)))
    small = crop.resize((nw, nh), Image.LANCZOS)
    out = Image.new("RGBA", (cell_w, cell_h), (0, 0, 0, 0))
    out.alpha_composite(small, ((cell_w - nw) // 2, cell_h - 8 - nh))
    return out


def crop_portrait(im, out_w=PORTRAIT_W, out_h=PORTRAIT_H):
    """立绘：取人物上半身（4:5），以头部为中心。"""
    bb = bbox(im)
    if bb is None:
        return Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
    x0, y0, x1, y1 = bb
    fh = y1 - y0 + 1
    fw = x1 - x0 + 1
    ch = min(fh, int(fh * 0.46))
    cw = int(ch * out_w / out_h)
    if cw > fw:                      # 人物太窄（侧身/野兽）：按宽度反推
        cw = fw
        ch = int(cw * out_h / out_w)
        ch = min(ch, fh)
    cx = head_anchor_x(im, bb)
    left = int(round(cx - cw * 0.5))
    left = max(0, min(left, im.width - cw))
    top = y0
    top = max(0, min(top, im.height - ch))
    crop = im.crop((left, top, left + cw, top + ch))
    return crop.resize((out_w, out_h), Image.LANCZOS)


# ── 入口 ─────────────────────────────────────────────────────────────
def cmd_single(a):
    im = clean(Image.open(a.src))
    sprite = fit_cell(im)
    os.makedirs(os.path.dirname(a.sprite), exist_ok=True)
    sprite.save(a.sprite)
    print("sprite", a.sprite, sprite.size)
    if a.portrait:
        # 野兽没有「上半身」可裁，整只放进 4:5
        if a.portrait_full:
            p = fit_cell(im, PORTRAIT_W, PORTRAIT_H,
                         max_w=PORTRAIT_W - 16, max_h=PORTRAIT_H - 16)
        else:
            p = crop_portrait(im)
        os.makedirs(os.path.dirname(a.portrait), exist_ok=True)
        p.save(a.portrait)
        print("portrait", a.portrait, p.size)


def frames_of(path, expect=4):
    im = clean(Image.open(path), keep_one=False)
    runs = split_row(im, expect=expect)
    if len(runs) != expect:
        raise SystemExit("%s: 切出 %d 帧，期望 %d" % (path, len(runs), expect))
    out = []
    for (x0, x1) in runs:
        sub = im.crop((max(0, x0 - 2), 0, min(im.width, x1 + 3), im.height))
        sub = keep_largest(sub)
        bb = bbox(sub)
        out.append(sub.crop((bb[0], bb[1], bb[2] + 1, bb[3] + 1)))
    return out


def cmd_sheet(a):
    rows = {}
    for name, path in (("down", a.down), ("right", a.right), ("up", a.up)):
        rows[name] = frames_of(path)
    rows["left"] = [f.transpose(Image.FLIP_LEFT_RIGHT) for f in rows["right"]]

    # 四个方向统一缩放：按最高的那一帧算，行内不再各缩各的
    tallest = max(f.height for key in rows for f in rows[key])
    scale = SPAN / float(tallest)

    sheet = Image.new("RGBA", (SHEET_W, SHEET_H), (0, 0, 0, 0))
    order = ["down", "left", "right", "up"]
    for r, name in enumerate(order):
        for c, f in enumerate(rows[name]):
            cell = place(f, SHEET_CELL_W, SHEET_CELL_H, scale, BASE_Y, True)
            sheet.alpha_composite(cell, (c * SHEET_CELL_W, r * SHEET_CELL_H))
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    sheet.save(a.out)
    print("walk sheet", a.out, sheet.size, "scale %.4f" % scale)

    if a.turn and a.idle_out:
        t = clean(Image.open(a.turn), keep_one=False)
        runs = split_row(t, expect=4)
        if len(runs) != 4:
            raise SystemExit("turnaround: 切出 %d 个，期望 4" % len(runs))
        figs = []
        for (x0, x1) in runs:
            sub = t.crop((max(0, x0 - 2), 0, min(t.width, x1 + 3), t.height))
            sub = keep_largest(sub)
            bb = bbox(sub)
            figs.append(sub.crop((bb[0], bb[1], bb[2] + 1, bb[3] + 1)))
        front, back, left, right = figs
        # 站姿身高对齐行走表里最高的那一帧（两脚并拢的过步帧），切换动画时不跳大小
        iscale = SPAN / float(tallest)
        idle = Image.new("RGBA", (SHEET_W, SHEET_H), (0, 0, 0, 0))
        for r, fig in enumerate([front, left, right, back]):
            cell = place(fig, SHEET_CELL_W, SHEET_CELL_H, iscale, BASE_Y, True)
            for c in range(4):
                idle.alpha_composite(cell, (c * SHEET_CELL_W, r * SHEET_CELL_H))
        idle.save(a.idle_out)
        print("idle sheet", a.idle_out, idle.size, "scale %.4f" % iscale)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("single")
    s.add_argument("--src", required=True)
    s.add_argument("--sprite", required=True)
    s.add_argument("--portrait", default="")
    s.add_argument("--portrait-full", action="store_true")
    s.set_defaults(fn=cmd_single)

    t = sub.add_parser("sheet")
    t.add_argument("--down", required=True)
    t.add_argument("--right", required=True)
    t.add_argument("--up", required=True)
    t.add_argument("--out", required=True)
    t.add_argument("--turn", default="")
    t.add_argument("--idle-out", default="")
    t.set_defaults(fn=cmd_sheet)

    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
