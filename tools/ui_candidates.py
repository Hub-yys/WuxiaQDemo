#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""挑出候选 UI 资源，打印尺寸，并生成若干张 montage 供肉眼抽查。"""
import os
import sys
from PIL import Image, ImageDraw

ROOT = "out_tex/ui"
OUT = "out_tex/ui_montage"
os.makedirs(OUT, exist_ok=True)

# 重点目录
DIRS = [
    "JH/JHNeoUI/UIAssets/Dialog",
    "JH/JHNeoUI/UIAssets/HUD",
    "JH/JHNeoUI/UIAssets/Quest",
    "JH/JHNeoUI/UIAssets/Common",
    "JH/JHNeoUI/UIAssets/Common/Buttons",
    "JH/JHNeoUI/UIAssets/Tips",
    "JH/JHNeoUI/UIAssets/System",
    "JH/JHNeoUI/UIAssets/Battle",
]


def collect(dirlist):
    out = []
    for d in dirlist:
        p = os.path.join(ROOT, d)
        if not os.path.isdir(p):
            continue
        for fn in sorted(os.listdir(p)):
            if not fn.lower().endswith(".png"):
                continue
            full = os.path.join(p, fn)
            try:
                with Image.open(full) as im:
                    w, h = im.size
            except Exception:
                continue
            out.append({"path": full, "rel": d, "name": fn, "w": w, "h": h})
    return out


def montage(items, out_name, cols=6, cell=200, title=""):
    if not items:
        return
    rows = (len(items) + cols - 1) // cols
    W = cols * cell
    H = rows * cell + 40
    sheet = Image.new("RGBA", (W, H), (32, 32, 40, 255))
    dr = ImageDraw.Draw(sheet)
    dr.text((8, 8), title or out_name, fill=(255, 230, 150, 255))
    for i, it in enumerate(items):
        cx = (i % cols) * cell
        cy = (i // cols) * cell + 40
        # 灰白棋盘底，便于看 alpha
        for by in range(0, cell - 30, 16):
            for bx in range(0, cell - 4, 16):
                c = (70, 70, 78, 255) if ((bx // 16 + by // 16) % 2 == 0) else (52, 52, 60, 255)
                dr.rectangle([cx + bx, cy + by, cx + bx + 15, cy + by + 15], fill=c)
        try:
            with Image.open(it["path"]) as im:
                im = im.convert("RGBA")
                im.thumbnail((cell - 8, cell - 34), Image.LANCZOS)
                sheet.alpha_composite(im, (cx + (cell - 4 - im.width) // 2, cy + 2))
        except Exception:
            pass
        # 文件名（截断）
        label = it["name"]
        if len(label) > 26:
            label = label[:24] + ".."
        dr.text((cx + 4, cy + cell - 30), label, fill=(220, 220, 230, 255))
        dr.text((cx + 4, cy + cell - 16), f'{it["w"]}x{it["h"]}', fill=(150, 200, 255, 255))
    sheet.convert("RGB").save(os.path.join(OUT, out_name), quality=92)
    print(f"  montage -> {OUT}/{out_name}  ({len(items)} 张)")


def main():
    allitems = collect(DIRS)
    print(f"共收集 {len(allitems)} 张")
    by_dir = {}
    for it in allitems:
        by_dir.setdefault(it["rel"], []).append(it)
    for d, items in by_dir.items():
        print(f"\n--- {d} ({len(items)}) ---")
        for it in items:
            print(f'   {it["w"]:5d}x{it["h"]:<5d}  {it["name"]}')
        short = d.split("/")[-1]
        montage(items, f"m_{short}.png", cols=6, cell=210, title=d)

    # 汇总大图：每个目录挑最多 24 张
    sel = []
    for d, items in by_dir.items():
        sel.extend(items[:24])
    montage(sel, "m_ALL.png", cols=8, cell=190, title="ALL CANDIDATES")


if __name__ == "__main__":
    main()
