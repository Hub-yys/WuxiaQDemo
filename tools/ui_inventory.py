#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""清点 out_tex/ui 原版 UI 资源：目录结构 + 文件名 + 尺寸 + 关键词分类。"""
import os
import sys
import json
from collections import defaultdict

from PIL import Image

ROOT = "out_tex/ui"

# 只关心游戏本体（跳过 L10N 多语言副本，否则全是重复）
SKIP_TOP = {"L10N"}

# 关键词 -> 猜测用途
KEYWORDS = [
    ("panel",      ["panel", "beijing", "bg", "frame", "kuang", "diban", "dise", "biankuang"]),
    ("button",     ["btn", "anniu", "button"]),
    ("tab",        ["biaoqian", "tab", "yexian"]),
    ("scroll",     ["juanzhou", "scroll", "juanshu"]),
    ("bar",        ["xuetiao", "hp", "mp", "bar", "jindutiao", "gauge", "tiao"]),
    ("icon_bg",    ["icon", "touxiang", "kuangdi", "dikuang"]),
    ("decoration", ["huawen", "wenli", "xian", "dai", "hua"]),
    ("arrow",      ["jiantou", "arrow", "sanjiao"]),
    ("check",      ["duigou", "check", "gou"]),
    ("quality",    ["pinzhi", "quality", "diaoluo"]),
    ("title",      ["biaoti", "title", "dabiaoti"]),
]


def guess_use(name: str, rel: str) -> list:
    low = (name + " " + rel).lower()
    hits = []
    for cat, keys in KEYWORDS:
        for k in keys:
            if k in low:
                hits.append(cat)
                break
    return hits or ["other"]


def main():
    rows = []
    per_dir = defaultdict(int)
    sizes = defaultdict(int)

    for dirpath, dirnames, filenames in os.walk(ROOT):
        rel_dir = os.path.relpath(dirpath, ROOT).replace("\\", "/")
        top = rel_dir.split("/")[0]
        if top in SKIP_TOP:
            dirnames[:] = []
            continue
        for fn in sorted(filenames):
            if not fn.lower().endswith(".png"):
                continue
            full = os.path.join(dirpath, fn)
            try:
                with Image.open(full) as im:
                    w, h = im.size
                    mode = im.mode
            except Exception as e:
                rows.append({"rel": rel_dir, "name": fn, "err": str(e)})
                continue
            rows.append({
                "rel": rel_dir,
                "name": fn,
                "w": w, "h": h,
                "mode": mode,
                "kb": round(os.path.getsize(full) / 1024.0, 1),
                "use": guess_use(fn, rel_dir),
            })
            per_dir[rel_dir] += 1

    # ---- 打印目录统计 ----
    print("=" * 78)
    print("目录分布（PNG 数量，降序）")
    print("=" * 78)
    for d, n in sorted(per_dir.items(), key=lambda kv: -kv[1])[:40]:
        print(f"{n:5d}  {d}")

    # ---- 分类统计 ----
    print()
    print("=" * 78)
    print("关键词分类")
    print("=" * 78)
    cat_rows = defaultdict(list)
    for r in rows:
        for c in r.get("use", []):
            cat_rows[c].append(r)
    for c in sorted(cat_rows, key=lambda k: -len(cat_rows[k])):
        print(f"{c:12s} {len(cat_rows[c]):5d}")

    # ---- panel / frame 类候选（重点）----
    print()
    print("=" * 78)
    print("面板/边框候选（按面积降序，取前 60）")
    print("=" * 78)
    panelish = []
    for r in rows:
        if "panel" in r.get("use", []):
            panelish.append(r)
    panelish.sort(key=lambda r: -(r["w"] * r["h"]))
    for r in panelish[:60]:
        print(f"{r['w']:5d}x{r['h']:<5d} {r['kb']:7.1f}KB  {r['rel']}/{r['name']}")

    # ---- 按钮候选 ----
    print()
    print("=" * 78)
    print("按钮候选")
    print("=" * 78)
    btns = [r for r in rows if "button" in r.get("use", [])]
    btns.sort(key=lambda r: r["name"])
    for r in btns[:80]:
        print(f"{r['w']:5d}x{r['h']:<5d} {r['rel']}/{r['name']}")

    # ---- 页签候选 ----
    print()
    print("=" * 78)
    print("页签候选")
    print("=" * 78)
    for r in [x for x in rows if "tab" in x.get("use", [])][:40]:
        print(f"{r['w']:5d}x{r['h']:<5d} {r['rel']}/{r['name']}")

    # ---- 血条候选 ----
    print()
    print("=" * 78)
    print("血条/进度条候选")
    print("=" * 78)
    for r in [x for x in rows if "bar" in x.get("use", [])][:40]:
        print(f"{r['w']:5d}x{r['h']:<5d} {r['rel']}/{r['name']}")

    # ---- HUD 目录全列 ----
    print()
    print("=" * 78)
    print("HUD 目录")
    print("=" * 78)
    for r in rows:
        if r["rel"].endswith("UIAssets/HUD"):
            print(f"{r['w']:5d}x{r['h']:<5d} {r['name']}")

    # ---- Battle 目录全列 ----
    print()
    print("=" * 78)
    print("Battle 目录")
    print("=" * 78)
    for r in rows:
        if r["rel"].endswith("UIAssets/Battle"):
            print(f"{r['w']:5d}x{r['h']:<5d} {r['name']}")

    # 写全量 JSON 供后续挑选
    with open("out_tex/ui/_inventory.json", "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    print()
    print(f"全量清单已写入 out_tex/ui/_inventory.json  共 {len(rows)} 张")


if __name__ == "__main__":
    main()
