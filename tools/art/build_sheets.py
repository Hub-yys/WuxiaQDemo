# -*- coding: utf-8 -*-
"""Assemble the final sheets from the four REAL generated rows.

Row order must match `player.gd`:
    0 = down  (front, walking toward the camera)
    1 = left  (profile, facing the left edge)
    2 = right (left row mirrored - we only generated one profile)
    3 = up    (back, seen from behind)

Previously `left/right/up` were faked by mirroring / recolouring the front row,
which is why walking left showed a front body and walking up showed a front body
with a dark head. Now each row comes from its own generation pass.

Usage:
    python build_sheets.py \
        --front _walk_sheet.png --side _side_sheet.png --back _back_sheet.png \
        --front-run _run_sheet.png --out-dir godot/assets/char
"""
import argparse
import os

import numpy as np
from PIL import Image

FW, FH = 128, 160


def load_row(path, cols):
    """Read a single-row strip of `cols` frames."""
    im = Image.open(path).convert("RGBA")
    out = []
    for c in range(cols):
        x0 = c * FW
        if x0 + FW <= im.width:
            out.append(im.crop((x0, 0, x0 + FW, min(FH, im.height))))
        else:
            out.append(Image.new("RGBA", (FW, FH), (0, 0, 0, 0)))
    #   pad vertically if the strip is shorter than a frame
    fixed = []
    for f in out:
        if f.height < FH:
            cell = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
            cell.alpha_composite(f, (0, FH - f.height))
            fixed.append(cell)
        else:
            fixed.append(f)
    return fixed


def shared_palette(rows, colors=32):
    """Quantise all rows together so the whole character uses ONE palette.

    Per-row quantisation gives each row its own palette and the character
    visibly shifts colour when turning - that reads as a glitch.

    The strip is laid out row by row; each row has its own frame count, so the
    x offset must advance by that row's width, not by a constant.
    """
    heights = FH
    total_w = max(sum(len(r) * FW for r in rows), FW)
    strip = Image.new("RGBA", (total_w, heights * len(rows)), (0, 0, 0, 0))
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

    #   slice back using per-row frame counts (NOT a running x offset that
    #   assumed every row had the same width)
    out = []
    for r, frames in enumerate(rows):
        row = []
        for c in range(len(frames)):
            row.append(strip.crop((c * FW, r * FH, (c + 1) * FW, (r + 1) * FH)))
        out.append(row)
    return out


def build(front, side, back, front_run, out_dir, colors=32):
    os.makedirs(out_dir, exist_ok=True)

    #   ---- walk: 4 frames, rows down/left/right/up ----
    wf = load_row(front, 4)
    wl = load_row(side, 4)
    wu = load_row(back, 4)
    wr = [f.transpose(Image.FLIP_LEFT_RIGHT) for f in wl]
    rows = [wf, wl, wr, wu]
    rows = shared_palette(rows, colors)

    sheet = Image.new("RGBA", (FW * 4, FH * 4), (0, 0, 0, 0))
    for r, frames in enumerate(rows):
        for c, f in enumerate(frames):
            sheet.alpha_composite(f, (c * FW, r * FH))
    p1 = os.path.join(out_dir, "player_shenqingya.png")
    sheet.save(p1)
    print("saved", p1, sheet.size)

    #   ---- run: 6 frames ----
    #   only the front row was generated for running; the other rows reuse the
    #   walk pose set so the run animation never falls back to a front view.
    rf = load_row(front_run, 6)
    rl = load_row(side, 4)
    ru = load_row(back, 4)
    #   stretch 4 poses to 6 by repeating the extremes
    rl6 = [rl[0], rl[0], rl[1], rl[2], rl[3], rl[3]]
    ru6 = [ru[0], ru[0], ru[1], ru[2], ru[3], ru[3]]
    rr6 = [f.transpose(Image.FLIP_LEFT_RIGHT) for f in rl6]
    rrows = [rf, rl6, rr6, ru6]
    rrows = shared_palette(rrows, colors)

    rsheet = Image.new("RGBA", (FW * 6, FH * 4), (0, 0, 0, 0))
    for r, frames in enumerate(rrows):
        for c, f in enumerate(frames):
            rsheet.alpha_composite(f, (c * FW, r * FH))
    p2 = os.path.join(out_dir, "player_shenqingya_run.png")
    rsheet.save(p2)
    print("saved", p2, rsheet.size)

    #   ---- report: every row must differ from every other row ----
    for name, rws in (("walk", rows), ("run", rrows)):
        print(name)
        for r, tag in enumerate(("down", "left", "right", "up")):
            a = np.asarray(rws[r][0], np.int16)
            for r2 in range(r + 1, 4):
                b = np.asarray(rws[r2][0], np.int16)
                d = float(np.abs(a - b).sum()) / 1e6
                if d < 0.05:
                    print("   !! %s vs %s identical (%.3f)" % (tag, ("down", "left", "right", "up")[r2], d))
        #   frame-to-frame motion within each row
        for r, tag in enumerate(("down", "left", "right", "up")):
            ds = []
            for c in range(len(rws[r]) - 1):
                a = np.asarray(rws[r][c], np.int16)
                b = np.asarray(rws[r][c + 1], np.int16)
                ds.append(round(float(np.abs(a - b).sum()) / 1e6, 2))
            print("   %-6s motion %s" % (tag, ds))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--front", required=True)
    ap.add_argument("--side", required=True)
    ap.add_argument("--back", required=True)
    ap.add_argument("--front-run", required=True)
    ap.add_argument("--out-dir", default="godot/assets/char")
    ap.add_argument("--colors", type=int, default=32)
    a = ap.parse_args()
    build(a.front, a.side, a.back, a.front_run, a.out_dir, a.colors)


if __name__ == "__main__":
    main()
