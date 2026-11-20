# -*- coding: utf-8 -*-
"""从原版角色纹理表里自动识别网格并切出每一帧。

用法:  python tools/ws_mapsprite.py
输出:  out_tex/demo_frames/<key>/<sheetname>_r<row>c<col>.png
       out_tex/demo_frames/_index.txt
"""
import os, sys, io
sys.path.insert(0, os.path.dirname(__file__))
import ws_tex
from PIL import Image

OUT = "out_tex/demo_frames"

# demo 角色 key -> (pak内 Characters 子路径, 优先纹理名列表)
DEMO = {
    "player":      ("TongYong/Hero_WuDang", ["Hero_WuDang"]),
    "npc_liubo":   ("TongYong/OldMan",      ["up", "OldMan"]),
    "npc_ahe":     ("TongYong/Girl",        ["up", "Girl"]),
    "npc_xiaoer":  ("TongYong/XiaoEr",      ["Up", "XiaoEr"]),
    "npc_laotie":  ("TongYong/TieJiang",    ["TieJiang_walk", "TieJiang"]),
    "npc_yaopo":   ("TongYong/OldWoMan",    ["up", "OldWoMan_walk"]),
    "npc_sunsao":  ("TongYong/MinNv_1",     ["up", "MinNv_1"]),
    "enemy_yegou": ("DongWu/TuGou",         ["TuGou"]),
    "enemy_yebianfu": ("DongWu/BianFu",     ["BianFu"]),
    "enemy_shanzei_zhencha": ("TongYong/ShanZei", ["ShanZei"]),
    "enemy_shanzei_louluo":  ("TongYong/ShanZei", ["ShanZei"]),
    "enemy_yezhu": ("DongWu/YeZhu",         ["YeZhu"]),
    "enemy_duzhu": ("DongWu/ZhiZhu",        ["ZhiZhu"]),
    "enemy_shanlang": ("DongWu/Lang",       ["Lang"]),
    "enemy_shanzei_toumu": ("TongYong/TuFeiTou", ["TuFeiTou"]),
}


def alpha_mask(img):
    """返回 (cols_present, rows_present) 布尔列表。"""
    a = img.getchannel("A")
    w, h = img.size
    px = a.load()
    cols = [False] * w
    rows = [False] * h
    for y in range(h):
        any_row = False
        for x in range(w):
            if px[x, y] > 8:
                cols[x] = True
                any_row = True
        rows[y] = any_row
    return cols, rows


def empty_runs(present):
    """返回连续 False 段的 (start, length)。"""
    runs = []
    i = 0
    n = len(present)
    while i < n:
        if not present[i]:
            j = i
            while j < n and not present[j]:
                j += 1
            runs.append((i, j - i))
            i = j
        else:
            i += 1
    return runs


def score_grid(w, h, cols, rows, ec, er):
    if w % cols or h % rows:
        return -1.0
    cw, ch = w // cols, h // rows
    hits = 0
    tot = 0
    for start, length in ec:
        # 空列 run 的边界应落在 cw 的整数倍上
        for edge in (start, start + length):
            tot += 1
            if edge % cw == 0:
                hits += 1
    for start, length in er:
        for edge in (start, start + length):
            tot += 1
            if edge % ch == 0:
                hits += 1
    if tot == 0:
        return -1.0
    return hits / float(tot)


def detect_grid(img):
    w, h = img.size
    cols_p, rows_p = alpha_mask(img)
    ec = empty_runs(cols_p)
    er = empty_runs(rows_p)
    best = None
    for cols in range(2, 13):
        for rows in range(2, 13):
            if w % cols or h % rows:
                continue
            cw, ch = w // cols, h // rows
            if cw < 8 or ch < 8 or cw > 260 or ch > 260:
                continue
            s = score_grid(w, h, cols, rows, ec, er)
            if s < 0:
                continue
            # 偏好接近正方形的帧
            sq = 1.0 - abs(cw - ch) / float(max(cw, ch))
            total = s * 2.0 + sq * 0.5
            if best is None or total > best[0]:
                best = (total, cols, rows, cw, ch, s)
    return best


def main():
    r = ws_tex.open_pak()
    entries = r.entries()
    os.makedirs(OUT, exist_ok=True)
    index = io.open(os.path.join(OUT, "_index.txt"), "w", encoding="utf-8")
    for key, (sub, pref) in sorted(DEMO.items()):
        base = "Wandering_Sword/Content/JH/Characters/%s/Textures/" % sub
        cand = [e for e in entries if e.startswith(base) and e.endswith(".uexp")]
        picked = None
        for p in pref:
            for e in cand:
                if os.path.basename(e)[:-5].lower() == p.lower():
                    picked = e
                    break
            if picked:
                break
        if picked is None:
            print("[MISS] %-22s %s" % (key, sub))
            index.write("%s\tMISS\t%s\n" % (key, sub))
            continue
        d = r.get(picked)
        res = ws_tex.extract(d)
        if not res or "image" not in res:
            print("[ERR ] %-22s %s" % (key, os.path.basename(picked)))
            continue
        img = res["image"]
        g = detect_grid(img)
        if not g:
            print("[NOGRID] %-22s %dx%d" % (key, img.size[0], img.size[1]))
            continue
        _, cols, rows, cw, ch, sc = g
        dk = os.path.join(OUT, key)
        os.makedirs(dk, exist_ok=True)
        img.save(os.path.join(dk, "_sheet.png"))
        n = 0
        for ry in range(rows):
            for cx in range(cols):
                f = img.crop((cx * cw, ry * ch, cx * cw + cw, ry * ch + ch))
                if f.getchannel("A").getbbox() is None:
                    continue
                f.save(os.path.join(dk, "%s_r%dc%d.png" % (os.path.basename(picked)[:-5], ry, cx)))
                n += 1
        print("[OK  ] %-22s %dx%d -> grid %dx%d cell %dx%d score %.2f frames %d"
              % (key, img.size[0], img.size[1], cols, rows, cw, ch, sc, n))
        index.write("%s\t%d x %d\tgrid %dx%d\tcell %dx%d\tframes %d\t%s\n"
                    % (key, img.size[0], img.size[1], cols, rows, cw, ch, n, os.path.basename(picked)))
    index.close()


if __name__ == "__main__":
    main()
