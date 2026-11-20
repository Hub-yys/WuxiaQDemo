#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
《逸剑风云决》pak 资源提取器（只读源游戏，不改动它）

目标：找出**场景贴图**（tile / 地面 / 建筑 / 装饰），导出成 PNG，
     给《沧海行》做参考或直接复用风格。

UE4 的贴图是 uasset（Texture2D），需要解析 uasset 才能拿到像素。
本脚本先做「清单 + 分类」，再针对图片类 uasset 做提取尝试。
"""

import io
import json
import struct
import sys
import zlib
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ue_pak_list import PakReader


def main():
    pak = Path(sys.argv[1])
    outdir = Path(sys.argv[2])
    outdir.mkdir(parents=True, exist_ok=True)

    r = PakReader(pak)
    print("version      :", r.version)
    print("mount        :", r.mount_point)
    print("num_entries  :", r.num_entries)
    print("parsed       :", len(r.entries))
    if not r.entries:
        print("!! entries 为空，解析失败")
        return 1

    names = [e["name"] for e in r.entries]

    # --- 扩展名分布 ---
    ext = Counter()
    for n in names:
        e = n.rsplit(".", 1)[-1].lower() if "." in n else "(none)"
        ext[e] += 1

    lines = []
    lines.append("total: %d" % len(names))
    lines.append("")
    lines.append("=== ext ===")
    for k, v in ext.most_common(30):
        lines.append("  %8d  .%s" % (v, k))

    # --- 顶层目录 ---
    top = Counter()
    for n in names:
        parts = n.split("/")
        top["/".join(parts[:4])] += 1
    lines.append("")
    lines.append("=== top dirs ===")
    for k, v in top.most_common(60):
        lines.append("  %8d  %s" % (v, k))

    # --- 找贴图 ---
    lines.append("")
    lines.append("=== textures (all .uasset containing 'texture') ===")
    tex = [n for n in names if "texture" in n.lower() and n.lower().endswith(".uasset")]
    lines.append("count: %d" % len(tex))
    for n in tex[:120]:
        lines.append("  " + n)

    # --- 找 tile/map 相关 ---
    for kw in ("tile", "tileset", "map", "village", "town", "scene", "background", "bg"):
        lines.append("")
        lines.append("=== kw: %s ===" % kw)
        hit = [n for n in names if kw in n.lower() and n.lower().endswith(".uasset")]
        lines.append("count: %d" % len(hit))
        for n in hit[:40]:
            lines.append("  " + n)

    p = outdir / "pak_manifest.txt"
    io.open(p, "w", encoding="utf-8").write("\n".join(lines))
    print("manifest ->", p)

    # 同时导出全部名字方便后续 grep
    p2 = outdir / "pak_names.txt"
    io.open(p2, "w", encoding="utf-8").write("\n".join(names))
    print("names    ->", p2, "(%d lines)" % len(names))

    r.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
