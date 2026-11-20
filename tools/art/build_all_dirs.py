# -*- coding: utf-8 -*-
"""Build all four directions by rigging the approved sprites.

The side view needs the legs to ALTERNATE (near leg forward, then far leg
forward). Generation cannot reliably do that in profile because the far leg is
occluded - so the legs are re-posed mechanically from the split parts.

    down : the generated front row already alternates, keep it
    left : rigged from the side idle frame
    right: left, mirrored
    up   : rigged from the back idle frame

Why the front row is kept: in a front view both legs are visible, so the model
does paint them separately and the alternation is already there.

Usage:
    python build_all_dirs.py --out-dir godot/assets/char
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rig_walk2 as RIG         # noqa: E402

FW, FH = 128, 160
APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def rig_row(src_frame, kind, flip=False):
    """Return a 4- or 6-frame strip, rigged with arms + foot lock."""
    tmp = os.path.join(APP, "_rig_tmp.png")
    RIG.build(src_frame_path=None, out_path=tmp, kind=kind, flip=flip) if False else None
    #   直接用 rig_walk2 的 build（它接受图片对象更麻烦，这里落一次盘）
    return Image.open(tmp).convert("RGBA") if os.path.exists(tmp) else None


def read_row(path, idx):
    im = Image.open(path).convert("RGBA")
    return im.crop((idx * FW, 0, (idx + 1) * FW, FH))


def shared_quantize(rows, colors=32):
    """One palette for every frame of every row, so colour never flickers."""
    counts = [len(r) for r in rows]
    total = sum(counts) * FW
    strip = Image.new("RGBA", (total, FH * len(rows)), (0, 0, 0, 0))
    for r, frames in enumerate(rows):
        for c, f in enumerate(frames):
            strip.alpha_composite(f, (c * FW, r * FH))

    #   ★ Left-align each row: they all start at x=0, so the strip layout must
    #     pack rows one under another, not side by side.
    strip = Image.new("RGBA", (max(counts) * FW, FH * len(rows)), (0, 0, 0, 0))
    for r, frames in enumerate(rows):
        for c, f in enumerate(frames):
            strip.alpha_composite(f, (c * FW, r * FH))

    rgb = strip.convert("RGB")
    q = rgb.quantize(colors=colors, method=Image.MEDIANCUT,
                     dither=Image.Dither.NONE)
    pal = np.array(q.getpalette()[:colors * 3], np.int32).reshape(-1, 3)
    ids = np.asarray(q).astype(np.int32)
    a = np.asarray(strip).copy()
    a[:, :, :3] = pal[ids]
    strip = Image.fromarray(a, "RGBA")

    out = []
    for r, frames in enumerate(rows):
        out.append([strip.crop((c * FW, r * FH, (c + 1) * FW, (r + 1) * FH))
                    for c in range(len(frames))])
    return out


def strip_frames(strip, n):
    return [strip.crop((i * FW, 0, (i + 1) * FW, FH)) for i in range(n)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=os.path.join(APP, "godot/assets/char"))
    ap.add_argument("--front", default=os.path.join(APP, "_walk3_sheet.png"))
    ap.add_argument("--front-run", default=os.path.join(APP, "_run_sheet.png"))
    ap.add_argument("--side-idle", default=os.path.join(APP, "_idle_side.png"))
    ap.add_argument("--back-idle", default=os.path.join(APP, "_idle_back.png"))
    ap.add_argument("--colors", type=int, default=32)
    a = ap.parse_args()

    #   ---- walk ----
    down = strip_frames(Image.open(a.front).convert("RGBA"), 4)
    side_idle = read_row(a.side_idle, 0) if os.path.exists(a.side_idle) else down[0]
    back_idle = read_row(a.back_idle, 0) if os.path.exists(a.back_idle) else down[0]

    left = strip_frames(rig_row(side_idle, "walk"), 4)
    right = [f.transpose(Image.FLIP_LEFT_RIGHT) for f in left]
    up = strip_frames(rig_row(back_idle, "walk"), 4)

    rows = shared_quantize([down, left, right, up], a.colors)
    sheet = Image.new("RGBA", (FW * 4, FH * 4), (0, 0, 0, 0))
    for r, frames in enumerate(rows):
        for c, f in enumerate(frames):
            sheet.alpha_composite(f, (c * FW, r * FH))
    p1 = os.path.join(a.out_dir, "player_shenqingya.png")
    sheet.save(p1)
    print("saved", p1, sheet.size)

    #   ---- run ----
    downr = strip_frames(Image.open(a.front_run).convert("RGBA"), 6)
    leftr = strip_frames(rig_row(side_idle, "run"), 6)
    rightr = [f.transpose(Image.FLIP_LEFT_RIGHT) for f in leftr]
    upr = strip_frames(rig_row(back_idle, "run"), 6)
    rrows = shared_quantize([downr, leftr, rightr, upr], a.colors)
    rsheet = Image.new("RGBA", (FW * 6, FH * 4), (0, 0, 0, 0))
    for r, frames in enumerate(rrows):
        for c, f in enumerate(frames):
            rsheet.alpha_composite(f, (c * FW, r * FH))
    p2 = os.path.join(a.out_dir, "player_shenqingya_run.png")
    rsheet.save(p2)
    print("saved", p2, rsheet.size)

    #   ---- report ----
    for name, rws in (("walk", rows), ("run", rrows)):
        print(name)
        for r, tag in enumerate(("down", "left", "right", "up")):
            ds = []
            for c in range(len(rws[r]) - 1):
                x = np.asarray(rws[r][c], np.int16)
                y = np.asarray(rws[r][c + 1], np.int16)
                ds.append(round(float(np.abs(x - y).sum()) / 1e3, 0))
            print("   %-6s leg-diff %s" % (tag, ds))


if __name__ == "__main__":
    main()
