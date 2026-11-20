# -*- coding: utf-8 -*-
"""Merge the generated walk / run rows into the sheets the engine expects.

`player.gd` reads:
    player_shenqingya.png     4 columns x 4 rows  (walk)
    player_shenqingya_run.png 6 columns x 4 rows  (run)
    rows = down / left / right / up

The generator only produces a **front (down)** row. For the other three rows we
cannot invent a true side or back view without another generation pass, so:

* `left` / `right` use the down row mirrored (a front-facing body read at a
  glance, and it keeps the leg phase correct),
* `up` is the down row with the face region darkened toward hair colour, which
  reads as the back of the head at 1x scale.

That is a deliberate compromise: it makes the animation correct and consistent
now, and a later pass can generate real side/back rows and simply overwrite.

Usage:
    python merge_sheets.py --walk walk_sheet.png --run run_sheet.png \
        --out-dir godot/assets/char
"""
import argparse
import os

import numpy as np
from PIL import Image

FW, FH = 128, 160


def to_frames(sheet_path, cols):
    im = Image.open(sheet_path).convert("RGBA")
    out = []
    for c in range(cols):
        out.append(im.crop((c * FW, 0, (c + 1) * FW, FH)))
    return out


def backface(frame):
    """Overpaint the head region with hair colour so it reads as the back of a head.

    The generated row only has a front view. For the `up` row the head must not
    show a face, so the whole head silhouette is filled with the hair tones that
    already exist in that frame (sampled from the top of the head), keeping the
    outer silhouette identical.
    """
    a = np.asarray(frame).copy()
    op = a[:, :, 3] > 40
    h = a.shape[0]
    y_max = int(FH * 0.26)                 # head occupies roughly the top quarter
    #   sample the darkest opaque colour near the crown = hair
    crown = a[max(0, int(FH * 0.03)):max(1, int(FH * 0.12))]
    cm = crown[:, :, 3] > 40
    if cm.any():
        px = crown[cm][:, :3].astype(np.int32)
        lum = px.mean(axis=1)
        hair = tuple(int(v) for v in px[lum <= np.percentile(lum, 35)].mean(axis=0))
    else:
        hair = (40, 34, 32)
    #   two tones so the back of the head is not flat
    hi = tuple(min(255, int(v * 1.7)) for v in hair)
    for y in range(min(y_max, h)):
        row = np.where(op[y])[0]
        if len(row) == 0:
            continue
        x0, x1 = row[0], row[-1]
        a[y, x0:x1 + 1, 0] = hair[0]
        a[y, x0:x1 + 1, 1] = hair[1]
        a[y, x0:x1 + 1, 2] = hair[2]
    #   a soft highlight band near the crown so it is not a solid blob
    yb = int(FH * 0.09)
    if yb < y_max:
        row = np.where(op[yb])[0]
        if len(row):
            m = (row[0] + row[-1]) // 2
            a[yb, max(row[0], m - 8):min(row[-1], m + 2), 0] = hi[0]
            a[yb, max(row[0], m - 8):min(row[-1], m + 2), 1] = hi[1]
            a[yb, max(row[0], m - 8):min(row[-1], m + 2), 2] = hi[2]
    return Image.fromarray(a, "RGBA")


def build(walk, run, out_dir):
    os.makedirs(out_dir, exist_ok=True)

    #   ---- walk: 4 cols ----
    wf = to_frames(walk, 4)
    ws = Image.new("RGBA", (FW * 4, FH * 4), (0, 0, 0, 0))
    for r in range(4):
        for c, f in enumerate(wf):
            if r == 1:            # left
                v = f.transpose(Image.FLIP_LEFT_RIGHT)
            elif r == 2:          # right
                v = f
            elif r == 3:          # up
                v = backface(f)
            else:                 # down
                v = f
            ws.alpha_composite(v, (c * FW, r * FH))
    p1 = os.path.join(out_dir, "player_shenqingya.png")
    ws.save(p1)
    print("saved", p1, ws.size)

    #   ---- run: 6 cols ----
    rf = to_frames(run, 6)
    rs = Image.new("RGBA", (FW * 6, FH * 4), (0, 0, 0, 0))
    for r in range(4):
        for c, f in enumerate(rf):
            if r == 1:
                v = f.transpose(Image.FLIP_LEFT_RIGHT)
            elif r == 2:
                v = f
            elif r == 3:
                v = backface(f)
            else:
                v = f
            rs.alpha_composite(v, (c * FW, r * FH))
    p2 = os.path.join(out_dir, "player_shenqingya_run.png")
    rs.save(p2)
    print("saved", p2, rs.size)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--walk", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--out-dir", default="godot/assets/char")
    a = ap.parse_args()
    build(a.walk, a.run, a.out_dir)


if __name__ == "__main__":
    main()
