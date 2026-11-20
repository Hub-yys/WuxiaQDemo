# -*- coding: utf-8 -*-
"""判定 UE4 角色精灵表 8 行的朝向映射，并导出 4 向 idle/walk 帧集。

判据（对每行的所有非空帧取平均）：
  bbox_w  相对格宽的占比 —— 侧面(profile)窄，正/背面宽
  skin    肤色像素数 —— 有脸 => 正面(down)，无脸 => 背面(up)
  dx      head 区 肤色重心 - 头发重心 —— 负=朝左, 正=朝右
  n       非空格数 —— 少=idle(4)，多=walk(6)

行序实测规律：0/1=left(idle/walk)  2/3=right  4/5=down  6/7=up
本脚本不硬编码该顺序，而是按判据推导，避免换角色后错位。
"""
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ws_tex

BG = (240, 230, 215)


def load_cells(pak_rel, rows=8, cols=6):
    r = ws_tex.open_pak()
    info = ws_tex.extract(r.get(pak_rel))
    if not info:
        return None
    img = info["image"].convert("RGBA")
    w, h = img.size
    cw, ch = w // cols, h // rows
    cells = []
    for ry in range(rows):
        cells.append([img.crop((cx * cw, ry * ch, cx * cw + cw, ry * ch + ch)) for cx in range(cols)])
    return cells, cw, ch, (w, h)


def row_stats(cells_row, cw, ch):
    ws, skins, dxs, n = [], [], [], 0
    syms = []
    for fr in cells_row:
        a = np.array(fr)
        al = a[:, :, 3]
        if al.max() <= 8:
            continue
        n += 1
        ys, xs = np.nonzero(al > 8)
        bw = xs.max() - xs.min() + 1
        ws.append(bw / float(cw))
        on = al > 100
        R = a[:, :, 0].astype(np.int16)
        G = a[:, :, 1].astype(np.int16)
        B = a[:, :, 2].astype(np.int16)
        skin = on & (R > 170) & (R > G + 25) & (G > B + 5) & (G > 90)
        hair = on & (R < 110) & (G < 110) & (B < 120)
        skins.append(int(skin.sum()))
        # 自对称度（居中后）
        sub = fr.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
        canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        canvas.paste(sub, ((cw - sub.width) // 2, ch - sub.height))
        bg = Image.new("RGB", (cw, ch), BG)
        bg.paste(canvas, (0, 0), canvas)
        f = np.array(bg, dtype=np.float32)
        syms.append(float(np.abs(f - f[:, ::-1]).mean()))
        if skin.sum() >= 6 and hair.sum() >= 6:
            y0, y1 = ys.min(), ys.max()
            hb = y0 + max(4, int((y1 - y0) * 0.45))
            hm = np.zeros_like(on)
            hm[y0:hb, :] = True
            sk_h, ha_h = hm & skin, hm & hair
            if sk_h.sum() >= 4 and ha_h.sum() >= 4:
                sy, sx = np.nonzero(sk_h)
                hy, hx = np.nonzero(ha_h)
                dxs.append(float(sx.mean() - hx.mean()))
    if n == 0:
        return None
    return {
        "n": n,
        "bw": float(np.mean(ws)),
        "skin": float(np.mean(skins)),
        "dx": float(np.mean(dxs)) if dxs else 0.0,
        "sym": float(np.mean(syms)),
    }


def classify(st):
    """st: list[dict|None] 长度 8 -> {row: (dir, kind)}"""
    live = [(i, s) for i, s in enumerate(st) if s]
    if not live:
        return {}
    bws = [s["bw"] for _, s in live]
    bw_lo, bw_hi = min(bws), max(bws)
    bw_mid = (bw_lo + bw_hi) / 2.0
    # 极端情况（所有行宽度接近）则退回自对称判据
    if bw_hi - bw_lo < 0.06:
        syms = sorted(s["sym"] for _, s in live)
        bw_mid = 999  # 全部归为 wide 组走 skin 判定
    out = {}
    for i, s in live:
        if s["bw"] >= bw_mid:      # 宽 -> 正面 / 背面
            out[i] = "down" if s["skin"] >= 10 else "up"
        else:                       # 窄 -> 左 / 右
            out[i] = "right" if s["dx"] > 0 else "left"
    # 若某朝向缺行（例如所有侧面都同号），用 dx 相对大小补
    have = set(out.values())
    for need in ("left", "right"):
        if need in have:
            continue
        other = "right" if need == "left" else "left"
        cand = [i for i, d in out.items() if d == other]
        if len(cand) >= 2:
            cand.sort(key=lambda i: st[i]["dx"])
            out[cand[0]] = need if need == "left" else out[cand[0]]
            out[cand[-1]] = other
    # 每朝向两行：帧数少的 = idle
    groups = {}
    for i, d in out.items():
        groups.setdefault(d, []).append((i, st[i]["n"]))
    final = {}
    for d, lst in groups.items():
        lst.sort(key=lambda x: (x[1], x[0]))
        for k, (i, n) in enumerate(lst):
            final[i] = (d, "idle" if k == 0 else "walk")
    return final


def export_quad(pak_rel, out_dir, target_w=0, target_h=0, rows=8, cols=6):
    """导出 4 向 × (idle, walk) 帧，命名 down_idle_0.png 等；返回元信息。"""
    got = load_cells(pak_rel, rows, cols)
    if not got:
        return None
    cells, cw, ch, (W, H) = got
    st = [row_stats(cells[i], cw, ch) for i in range(rows)]
    final = classify(st)
    os.makedirs(out_dir, exist_ok=True)
    meta = {"cell": [cw, ch], "rows": {}, "dirs": {}}
    for i, (d, kind) in sorted(final.items()):
        meta["rows"][i] = {"dir": d, "kind": kind, "n": st[i]["n"],
                           "bw": round(st[i]["bw"], 3), "skin": int(st[i]["skin"]),
                           "dx": round(st[i]["dx"], 2)}
        fr = [c for c in cells[i] if np.array(c)[:, :, 3].max() > 8]
        meta["dirs"].setdefault(d, {})[kind] = len(fr)
        for k, c in enumerate(fr):
            # 统一裁到内容 bbox 再放到固定画布，保证不同角色对齐
            a = np.array(c)
            ys, xs = np.nonzero(a[:, :, 3] > 8)
            sub = c.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
            canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
            canvas.paste(sub, ((cw - sub.width) // 2, ch - sub.height))
            if target_w and target_h:
                canvas = canvas.resize((target_w, target_h), Image.LANCZOS)
            canvas.save(os.path.join(out_dir, "%s_%s_%d.png" % (d, kind, k)))
    return meta


if __name__ == "__main__":
    targets = [
        ("ChangShengDian/BaiWeiYi_1", "up"),
        ("TongYong/Girl", "up"),
        ("TongYong/OldMan", "up"),
        ("TongYong/MinNv_1", "up"),
        ("TongYong/XiaoEr", "Up"),
        ("TongYong/OldWoMan", "up"),
        ("TongYong/Hero_WuDang", "Hero_WuDang"),
    ]
    for base, name in targets:
        rel = "Wandering_Sword/Content/JH/Characters/%s/Textures/%s.uexp" % (base, name)
        got = load_cells(rel)
        if not got:
            print("MISS", base, name); continue
        cells, cw, ch, size = got
        st = [row_stats(cells[i], cw, ch) for i in range(8)]
        final = classify(st)
        print("=== %s/%s  sheet %dx%d cell %dx%d ===" % (base, name, size[0], size[1], cw, ch))
        for i in range(8):
            s = st[i]
            if not s:
                print("  r%d EMPTY" % i); continue
            d, k = final.get(i, ("?", "?"))
            print("  r%d n=%d bw=%.2f skin=%3d dx=%+5.2f sym=%5.2f -> %s %s"
                  % (i, s["n"], s["bw"], int(s["skin"]), s["dx"], s["sym"], d, k))
        print()
