#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""统计 pak 里的资源分布，输出到 UTF-8 文件"""
import sys
import io
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ue_pak_list import PakReader

pak = Path(sys.argv[1])
outpath = Path(sys.argv[2])

r = PakReader(pak)
names = [e["name"] for e in r.entries]

lines = []
lines.append("total entries: %d" % len(names))

# 按扩展名统计
ext = Counter()
for n in names:
    e = n.rsplit(".", 1)[-1].lower() if "." in n else "(none)"
    ext[e] += 1
lines.append("")
lines.append("=== 扩展名统计 ===")
for k, v in ext.most_common(25):
    lines.append("  %7d  .%s" % (v, k))

# 按顶层目录
lines.append("")
lines.append("=== 顶层目录 ===")
top = Counter()
for n in names:
    parts = n.split("/")
    top["/".join(parts[:3])] += 1
for k, v in top.most_common(50):
    lines.append("  %7d  %s" % (v, k))

# 找贴图相关
lines.append("")
lines.append("=== 含 Tile/Map/Scene/Land 的路径（前 60）===")
kw = ("tile", "map", "scene", "land", "terrain", "ground", "village", "town")
hit = [n for n in names if any(k in n.lower() for k in kw)]
lines.append("命中 %d 条" % len(hit))
for n in hit[:60]:
    lines.append("  " + n)

# 找 Texture2D 的 UI/环境图
lines.append("")
lines.append("=== 含 Texture 且含 Village/Wutong 的（前 40）===")
hit2 = [n for n in names if ("village" in n.lower() or "wutong" in n.lower() or "town" in n.lower())]
lines.append("命中 %d 条" % len(hit2))
for n in hit2[:40]:
    lines.append("  " + n)

io.open(outpath, "w", encoding="utf-8").write("\n".join(lines))
r.close()
print("written:", outpath)
