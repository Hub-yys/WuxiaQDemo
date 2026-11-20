#!/usr/bin/env bash
# =====================================================================
#  png2pixel — 一张插画 → Godot 四向精灵表
#
#  用法:
#    ./make_sprite.sh <src.png> <out.png> [frame] [colors]
#
#  例:
#    ./make_sprite.sh godot/assets/portrait/shenqingya.png \
#                      godot/assets/char/player_shenqingya.png 128x160 10
#
#  这是 10 轮迭代的结论落地：**不要缩图，要分割成色域再按块重绘**。
#  详见 png2pixel.py 顶部注释。
# =====================================================================
set -euo pipefail

SRC="${1:?usage: make_sprite.sh <src> <out> [frame] [colors]}"
OUT="${2:?usage: make_sprite.sh <src> <out> [frame] [colors]}"
FRAME="${3:-128x160}"
COLORS="${4:-10}"

HERE="$(cd "$(dirname "$0")" && pwd)"
PY="${DSH_PY:-C:/Users/86176/.dsh/dsh-runtimes/dsh-primary-runtime/dependencies/python/python.exe}"

"$PY" "$HERE/png2pixel.py" \
    --src "$SRC" \
    --out "$OUT" \
    --frame "$FRAME" \
    --colors "$COLORS" \
    --body-cell 5 \
    --face-cell 2 \
    --face-ratio 0.28 \
    --tones 3

echo "--- metrics ---"
"$PY" - "$OUT" <<'PY'
import sys
import numpy as np
from PIL import Image

im = Image.open(sys.argv[1]).convert("RGBA")
fw, fh = im.width // 4, im.height // 4
a = np.asarray(im.crop((0, 0, fw, fh)))
m = a[:, :, 3] > 8
if not m.any():
    print("EMPTY FRAME")
    raise SystemExit(1)

# same-colour horizontal run length (the metric that decides "pixel art")
runs = []
for y in range(fh):
    x = 0
    while x < fw:
        if not m[y, x]:
            x += 1
            continue
        c = a[y, x, :3]
        n = 0
        while x < fw and m[y, x] and (a[y, x, :3] == c).all():
            n += 1
            x += 1
        runs.append(n)

rows = np.where(m.any(axis=1))[0]
cols = np.where(m.any(axis=0))[0]
print("  same-colour run  p50 = %.0f   (NPC reference 5)" % np.percentile(runs, 50))
print("  width fill       %.0f%%        (NPC reference 60-80%%)"
      % (100.0 * (cols[-1] - cols[0] + 1) / fw))
print("  height           %d / %d" % (rows[-1] - rows[0] + 1, fh))
print("  colours          %d" % len(np.unique(a[m][:, :3], axis=0)))
PY
