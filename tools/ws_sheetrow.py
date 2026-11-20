# -*- coding: utf-8 -*-
"""自动判定精灵表每行朝向（left/right/down/up）+ 静/动。

判据（全部在「居中到同一画布」后计算）：
  1. sym   = diff(frame, flip(frame))         自对称 -> 正面 or 背面
  2. skin  = 肤色像素数                        无肤色 -> 背面
  3. dx    = head 区 肤色重心 - 头发重心       <0 朝左, >0 朝右
  4. n     = 该行非空格数                      4=静, 6=动
行标签顺序按 dir 分组后，同 dir 的两行里帧数少的为 idle，多的为 walk。
"""
import sys
sys.path.insert(0, "tools")
import numpy as np
from PIL import Image
import ws_tex

BG = (240, 230, 215)
DIRS = ("down", "left", "right", "up")


def load_sheet(path, rows=8, cols=6):
    r = ws_tex.open_pak()
    img = ws_tex.extract(r.get(path))["image"].convert("RGBA")
    w, h = img.size
    cw, ch = w // cols, h // rows
    cells = []
    for ry in range(rows):
        line = []
        for cx in range(cols):
            c = img.crop((cx * cw, ry * ch, cx * cw + cw, ry * ch + ch))
            line.append(c)
        cells.append(line)
    return cells, cw, ch


def center(fr, cw, ch):
    a = np.array(fr)
    al = a[:, :, 3]
    if al.max() <= 8:
        return None
    ys, xs = np.nonzero(al > 8)
    sub = fr.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    canvas.paste(sub, ((cw - sub.width) // 2, ch - sub.height))
    bg = Image.new("RGB", (cw, ch), BG)
    bg.paste(canvas, (0, 0), canvas)
    return bg


def stats(frames, cw, ch):
    """一行统计：sym / skin / dx / 非空格数。"""
    syms, dxs, skins = [], [], []
    n = 0
    for fr in frames:
        a = np.array(fr)
        al = a[:, :, 3]
        if al.max() <= 8:
            continue
        n += 1
        c = center(fr, cw, ch)
        f = np.array(c, dtype=np.float32)
        syms.append(float(np.abs(f - f[:, ::-1]).mean()))
        R = a[:, :, 0].astype(np.int16)
        G = a[:, :, 1].astype(np.int16)
        B = a[:, :, 2].astype(np.int16)
        on = al > 100
        skin = on & (R > 170) & (R > G + 25) & (G > B + 5) & (G > 90)
        hair = on & (R < 110) & (G < 110) & (B < 120)
        skins.append(int(skin.sum()))
        ys, xs = np.nonzero(on)
        if len(ys) and skin.sum() >= 6 and hair.sum() >= 6:
            y0, y1 = ys.min(), ys.max()
            hb = y0 + max(4, int((y1 - y0) * 0.45))
            hm = np.zeros_like(on)
            hm[y0:hb, :] = True
            sk_h = hm & skin
            ha_h = hm & hair
            if sk_h.sum() >= 4 and ha_h.sum() >= 4:
                sy, sx = np.nonzero(sk_h)
                hy, hx = np.nonzero(ha_h)
                dxs.append(float(sx.mean() - hx.mean()))
    if n == 0:
        return None
    return {
        "n": n,
        "sym": sum(syms) / len(syms) if syms else 99.0,
        "skin": int(np.mean(skins)) if skins else 0,
        "dx": sum(dxs) / len(dxs) if dxs else 0.0,
    }


def classify(rows_stats):
    """rows_stats: list[dict|None] —— 返回 {row_index: (dir, kind)}。"""
    live = [(i, s) for i, s in enumerate(rows_stats) if s]
    if not live:
        return {}
    symmet = [s["sym"] for _, s in live]
    sym_lo = min(symmet)
    sym_hi = max(symmet)
    sym_thresh = (sym_lo + sym_hi) / 2.0

    out = {}
    sides = []
    for i, s in live:
        if s["sym"] <= sym_thresh:
            if s["skin"] >= 10:
                out[i] = "down"
            else:
                out[i] = "up"
        else:
            sides.append((i, s))
    # 侧面：按 dx 符号分左右；若同号则按相对大小分（较大的为正、较小的取反）
    if sides:
        pos = [x for x in sides if x[1]["dx"] > 0]
        neg = [x for x in sides if x[1]["dx"] <= 0]
        if pos and neg:
            for i, _ in pos: out[i] = "right"
            for i, _ in neg: out[i] = "left"
        else:
            # 全部同号 -> 按 |dx| 排序，前一半 left，后一半 right
            ordered = sorted(sides, key=lambda x: x[1]["dx"])
            half = len(ordered) // 2
            for k, (i, _) in enumerate(ordered):
                out[i] = "left" if k < half else "right"
    return out


def analyse(path, rows=8, cols=6, verbose=True):
    cells, cw, ch = load_sheet(path, rows, cols)
    st = [stats(cells[i], cw, ch) for i in range(rows)]
    labels = classify(st)
    if verbose:
        print("=== %s  cell %dx%d ===" % (path.rsplit("/", 1)[-1], cw, ch))
        for i, s in enumerate(st):
            if not s:
                print("  r%d  EMPTY" % i); continue
            print("  r%d n=%d sym=%5.2f skin=%4d dx=%+6.2f -> %s"
                  % (i, s["n"], s["sym"], s["skin"], s["dx"], labels.get(i, "?")))
        # 每 dir 里挑 idle/walk
        final = {}
        for i, d in labels.items():
            final.setdefault(d, []).append((i, st[i]["n"]))
        for d, lst in final.items():
            lst.sort(key=lambda x: x[1])
            for k, (i, n) in enumerate(lst):
                kind = "idle" if k == 0 else "walk"
                if verbose:
                    print("  row %d -> %s %s (n=%d)" % (i, d, kind, n))
        return labels, st, cw, ch
    return labels, st, cw, ch


if __name__ == "__main__":
    targets = [
        "Wandering_Sword/Content/JH/Characters/ChangShengDian/BaiWeiYi_1/Textures/up.uexp",
        "Wandering_Sword/Content/JH/Characters/TongYong/Girl/Textures/up.uexp",
        "Wandering_Sword/Content/JH/Characters/TongYong/OldMan/Textures/up.uexp",
        "Wandering_Sword/Content/JH/Characters/TongYong/Hero_WuDang/Textures/Hero_WuDang.uexp",
    ]
    for t in targets:
        try:
            analyse(t)
            print()
        except Exception as e:
            print("ERR", t, e)
