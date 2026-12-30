# -*- coding: utf-8 -*-
"""重设计正/背面（down / up）行走：真实步态周期，纵深迈步。

## 原图的问题

down / up 两行四帧脚底全在 y=158，**没有步幅**；f0/f2 逐像素相同。
之前几版合成被否的原因：
  · 整腿横移/躯干剪切  -> 左右晃动
  · 抬腿压在袍摆上     -> 像瘸腿 / 膝头穿布
  · 原地循环演示       -> 像原地踏步

## 本版做法（只变换原有像素，不新画、不插值渐变）

1. 把每条腿（胫+靴）从原图抠成**独立部件**（LEG_WIN 窗口，紧 bbox）；
2. 按步态周期给每只脚一个 (落点 y, 纵深缩放)：
     着地前脚 = 更低更大(158, 1.06)   —— 离镜头近
     着地后脚 = 更高更小(150, 0.94)   —— 离镜头远
     摆动脚   = 收起(148, 1.0)
     支撑中脚 = (154, 1.0)
   部件用 NEAREST 缩放后按落点放置，x 中心不变（**无横向位移**）；
3. 腿部件永远画在袍摆**下面**：袍摆盖住大腿，只露出靴子，
   抬脚表现为靴子变短离地，不会顶穿布面；
4. 袍摆/躯干只做**垂直** bob（过渡帧上抬 2px，露出更多胫部），无剪切；
5. up（背向走远）把纵深反过来：前脚更高更小、后脚更低更大；
6. walk 第 0 帧 = 双脚着地的接触姿（待机复用该帧，不会单腿）。

周期：接触A -> 右摆 -> 接触B -> 左摆（4 帧）；跑 = 再加两帧腾空。

## 用法

    python fb_walk_step.py                 # 就地处理 walk / run 两张表
    python fb_walk_step.py --preview D:/x  # 额外输出 4x 逐帧条带 PNG

⚠️ 就地修改：不要对同一张表重复运行，重做请先从 git 恢复贴图。
"""
import argparse
import os

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))
CHAR = os.path.join(APP, "godot", "assets", "char")

FW, FH = 128, 160
LEG_WIN = {
    "L": [(141, 147, 44, 57), (148, FH, 36, 60)],
    "R": [(141, 147, 69, 82), (148, FH, 66, 90)],
}

# (y, scale)：y = 靴底落点；scale = 纵深大小
FWD = (158, 1.12)     # 前脚：更低更大，靴子完整露出
BACK = (148, 0.92)    # 后脚：略高略小，保持双脚着地的站姿可读
MID = (154, 1.04)     # 支撑中脚
SWING = (142, 0.94)   # 摆动脚：收起，几乎藏进袍摆
AIR = (149, 1.00)

# 每帧 (左脚, 右脚, 袍摆垂直 bob)
WALK_PHASES = [
    (FWD, BACK, 0),    # 接触 A：左脚前、右脚后，双脚着地（= 待机姿）
    (MID, SWING, 5),   # 右脚摆动收起，身体抬起
    (BACK, FWD, 0),    # 接触 B
    (SWING, MID, 5),   # 左脚摆动收起，身体抬起
]
RUN_PHASES = [
    (FWD, BACK, 0),
    (MID, SWING, 5),
    (BACK, FWD, 0),
    (SWING, MID, 5),
    (AIR, AIR, 4),     # 腾空
    (AIR, AIR, 4),
]


def _leg_unit(frame, side):
    a = np.asarray(frame)
    mask = np.zeros(a.shape[:2], dtype=bool)
    for y0, y1, x0, x1 in LEG_WIN[side]:
        mask[y0:y1, x0:x1] = a[y0:y1, x0:x1, 3] > 16
    ys, xs = np.where(mask)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    unit = a[y0:y1, x0:x1].copy()
    cx = (x0 + x1) / 2.0
    return unit, cx


def _clear_legs(a, side):
    for y0, y1, x0, x1 in LEG_WIN[side]:
        a[y0:y1, x0:x1] = 0


def _place(dst, unit, cx, foot_y, scale):
    im = Image.fromarray(unit, "RGBA")
    w = max(1, int(round(im.width * scale)))
    h = max(1, int(round(im.height * scale)))
    im = im.resize((w, h), Image.NEAREST)
    u = np.asarray(im)
    top = foot_y - h + 1
    left = int(round(cx - w / 2.0))
    h2, w2 = u.shape[:2]
    ys0, ys1 = max(0, top), min(dst.shape[0], top + h2)
    xs0, xs1 = max(0, left), min(dst.shape[1], left + w2)
    if ys0 >= ys1 or xs0 >= xs1:
        return
    sub = u[ys0 - top:ys1 - top, xs0 - left:xs1 - left]
    m = sub[:, :, 3] > 0
    dst[ys0:ys1, xs0:xs1][m] = sub[m]


def step_frame(frame, phase, back_view=False):
    left, right, bob = phase
    if back_view:
        left, right = right, left      # 走远：纵深反转
    a = np.array(frame)
    units = {}
    for side in ("L", "R"):
        units[side] = _leg_unit(frame, side)
        _clear_legs(a, side)

    legs = np.zeros_like(a)
    _place(legs, units["L"][0], units["L"][1], left[0], left[1])
    _place(legs, units["R"][0], units["R"][1], right[0], right[1])

    # 袍摆/躯干只做垂直 bob：上抬 bob 行，露出更多胫部
    base = np.zeros_like(a)
    if bob:
        base[:FH - bob] = a[bob:]
    else:
        base[:] = a
    out = legs.copy()
    m = base[:, :, 3] > 0
    out[m] = base[m]
    return Image.fromarray(out, "RGBA")


def process_sheet(path, cols, phases):
    im = Image.open(path).convert("RGBA")
    assert im.width == cols * FW and im.height == 4 * FH, (path, im.size)
    out = im.copy()
    for row in (0, 3):
        for c in range(cols):
            fr = im.crop((c * FW, row * FH, (c + 1) * FW, (row + 1) * FH))
            out.paste(step_frame(fr, phases[c % len(phases)], row == 3),
                      (c * FW, row * FH))
    out.save(path)
    return out


def diff_report(sheet, cols):
    a = np.asarray(sheet).astype(np.int16)
    lines = []
    for row in (0, 3):
        vals = []
        for c in range(1, cols):
            f0 = a[row * FH:(row + 1) * FH, :FW]
            fc = a[row * FH:(row + 1) * FH, c * FW:(c + 1) * FW]
            op = (f0[:, :, 3] > 8) | (fc[:, :, 3] > 8)
            d = np.abs(f0 - fc).sum(axis=2) > 24
            vals.append("%.0f%%" % (100.0 * (d & op).sum() / max(1, op.sum())))
        lines.append("row%d: %s" % (row, " ".join(vals)))
    return lines


def preview(sheet, cols, out_base, z=4):
    for row, tag in ((0, "down"), (3, "up")):
        W = cols * (FW * z + 8)
        canvas = Image.new("RGB", (W, FH * z), (120, 126, 136))
        for c in range(cols):
            fr = sheet.crop((c * FW, row * FH, (c + 1) * FW, (row + 1) * FH))
            fr = fr.resize((FW * z, FH * z), Image.NEAREST)
            canvas.paste(fr, (c * (FW * z + 8), 0), fr)
        p = "%s_%s.png" % (out_base, tag)
        canvas.save(p)
        print("preview:", p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--walk", default=os.path.join(CHAR, "player_shenqingya.png"))
    ap.add_argument("--run", default=os.path.join(CHAR, "player_shenqingya_run.png"))
    ap.add_argument("--preview", default="")
    a = ap.parse_args()

    for path, cols, phases, label in (
            (a.walk, 4, WALK_PHASES, "walk"),
            (a.run, 6, RUN_PHASES, "run")):
        if not os.path.exists(path):
            print("skip missing", path)
            continue
        sheet = process_sheet(path, cols, phases)
        print(label, "frames f1.. vs f0:", " | ".join(diff_report(sheet, cols)))
        if a.preview:
            preview(sheet, cols, "%s_%s" % (a.preview, label))


if __name__ == "__main__":
    main()
