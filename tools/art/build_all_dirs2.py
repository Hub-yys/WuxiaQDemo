# -*- coding: utf-8 -*-
"""Build all four directions with rigged legs AND arms, foot-locked.

Row order matches player.gd:  0=down 1=left 2=right 3=up

    down : the AI-generated front row (both legs visible, alternation present)
    left : rigged from the side idle frame (legs alternate, arms swing)
    right: left mirrored
    up   : rigged from the back idle frame

`rig_walk2` splits five parts (torso / near+far arm / near+far leg), rotates the
limbs about hip and shoulder pivots, and locks each frame's foot to one baseline
so nothing floats.

Usage:
    python build_all_dirs2.py
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rig_walk2 as RIG          # noqa: E402

FW, FH = 128, 160
APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


BASE_FOOT = 158      # every frame's lowest opaque row lands here


def _foot_lock_frame(f, baseline=BASE_FOOT):
    """Shift a frame vertically so its lowest pixel sits on `baseline`."""
    m = np.asarray(f)[:, :, 3] > 8
    if not m.any():
        return f
    foot = int(np.where(m.any(axis=1))[0][-1])
    shift = baseline - foot
    if shift == 0:
        return f
    g = Image.new("RGBA", f.size, (0, 0, 0, 0))
    g.alpha_composite(f, (0, shift))
    return g


def strip_frames(strip, n):
    return [_foot_lock_frame(strip.crop((i * FW, 0, (i + 1) * FW, FH)))
            for i in range(n)]


def read_frame(path):
    im = Image.open(path).convert("RGBA")
    return im.crop((0, 0, FW, FH))


def rig_strip(src_frame, kind, tmp_tag, flip=False):
    """Rig one idle frame into a walk/run strip via rig_walk2.build."""
    tmp_src = os.path.join(APP, "_rig_src_%s.png" % tmp_tag)
    tmp_out = os.path.join(APP, "_rig_out_%s.png" % tmp_tag)
    src_frame.save(tmp_src)
    RIG.build(tmp_src, tmp_out, kind=kind, flip=flip)
    return Image.open(tmp_out).convert("RGBA")


def quantize_all(rows, colors=32):
    """One palette across every frame of every row so colour never flickers."""
    maxc = max(len(r) for r in rows)
    strip = Image.new("RGBA", (maxc * FW, FH * len(rows)), (0, 0, 0, 0))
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=os.path.join(APP, "godot/assets/char"))
    ap.add_argument("--front", default=os.path.join(APP, "_walk3_sheet.png"))
    ap.add_argument("--front-run", default=os.path.join(APP, "_run_sheet.png"))
    ap.add_argument("--side-idle", default=os.path.join(APP, "_idle_side.png"))
    ap.add_argument("--back-idle", default=os.path.join(APP, "_idle_back.png"))
    ap.add_argument("--colors", type=int, default=32)
    a = ap.parse_args()

    side_idle = read_frame(a.side_idle)
    back_idle = read_frame(a.back_idle)

    #   ---- walk ----
    down = strip_frames(Image.open(a.front).convert("RGBA"), 4)
    left = strip_frames(rig_strip(side_idle, "walk", "side_w"), 4)
    right = [f.transpose(Image.FLIP_LEFT_RIGHT) for f in left]
    up = strip_frames(rig_strip(back_idle, "walk", "back_w"), 4)

    rows = quantize_all([down, left, right, up], a.colors)
    sheet = Image.new("RGBA", (FW * 4, FH * 4), (0, 0, 0, 0))
    for r, frames in enumerate(rows):
        for c, f in enumerate(frames):
            sheet.alpha_composite(f, (c * FW, r * FH))
    p1 = os.path.join(a.out_dir, "player_shenqingya.png")
    sheet.save(p1)
    print("saved", p1, sheet.size)

    #   ---- run ----
    downr = strip_frames(Image.open(a.front_run).convert("RGBA"), 6)
    leftr = strip_frames(rig_strip(side_idle, "run", "side_r"), 6)
    rightr = [f.transpose(Image.FLIP_LEFT_RIGHT) for f in leftr]
    upr = strip_frames(rig_strip(back_idle, "run", "back_r"), 6)

    rrows = quantize_all([downr, leftr, rightr, upr], a.colors)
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
            feet = []
            for c in range(len(rws[r])):
                m = np.asarray(rws[r][c])[:, :, 3] > 8
                feet.append(int(np.where(m.any(axis=1))[0][-1]) if m.any() else -1)
            print("   %-6s motion %s  feet %s" % (tag, ds, feet))


if __name__ == "__main__":
    main()
