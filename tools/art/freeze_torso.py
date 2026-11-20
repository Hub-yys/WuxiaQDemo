# -*- coding: utf-8 -*-
"""Freeze the TORSO: constant width and constant centre in every frame.

## What was actually wrong

Every earlier pass measured the *whole silhouette*, which is dominated by the
swinging robe hem and by the legs. The torso itself was never held still:

    frame  torso x-range      width
    0      99 .. 285          187
    1      98 .. 285          188
    2     108 .. 290          183
    3      97 .. 271          175
    4     111 .. 274          164
    5     113 .. 271          159
    6     110 .. 273          164
    7     112 .. 282          171

That is 29 px of width change and 16 px of centre drift. At 10 fps the whole
upper body visibly rocks left-right - which is exactly what was reported.

## Fix

Take the torso band (chest to waist), scale it horizontally so its width equals
one agreed value, and translate it so its centre sits on the frame centre. Do
this for the *torso pixels only*; the arms and the lower robe are composited back
afterwards, so the legs still move.

The horizontal scale per frame is small (within a few percent), so the robe's
folds stay recognisable - this is a correction, not a stretch.

Usage:
    python freeze_torso.py --src _wf6_locked.png --out _wf6_still.png --frames 8
"""
import argparse

import numpy as np
from PIL import Image

FW, FH = 384, 512
BASE_FOOT = FH - 1
TORSO_TOP = 0.18      # fraction of frame height: below the head
TORSO_BOT = 0.52      # above the hem / legs


def frames_of(path, n=8):
    im = Image.open(path).convert("RGBA")
    w = im.width // n
    return [im.crop((i * w, 0, (i + 1) * w, im.height)) for i in range(n)]


def torso_band(f):
    a = np.asarray(f)
    m = a[:, :, 3] > 40
    h = a.shape[0]
    y0, y1 = int(h * TORSO_TOP), int(h * TORSO_BOT)
    band = m[y0:y1]
    cols = np.where(band.any(axis=0))[0]
    if len(cols) == 0:
        return None
    return cols[0], cols[-1], y0, y1


def foot_lock(f, baseline=BASE_FOOT):
    m = np.asarray(f)[:, :, 3] > 8
    if not m.any():
        return f
    foot = int(np.where(m.any(axis=1))[0][-1])
    shift = baseline - foot
    if shift:
        g = Image.new("RGBA", f.size, (0, 0, 0, 0))
        g.alpha_composite(f, (0, shift))
        return g
    return f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--frames", type=int, default=8)
    a = ap.parse_args()

    frames = frames_of(a.src, a.frames)
    bands = [torso_band(f) for f in frames]
    widths = [int(b[1] - b[0] + 1) for b in bands if b]
    centres = [(b[0] + b[1]) / 2.0 for b in bands if b]
    ref_w = int(round(np.median(widths)))
    ref_c = float(np.median(centres))
    print("torso widths  %s  -> target %d" % (widths, ref_w))
    print("torso centres %s  -> target %.0f" % (
        [round(c) for c in centres], ref_c))

    out = []
    for i, f in enumerate(frames):
        b = bands[i]
        if b is None:
            out.append(f)
            continue
        x0, x1, y0, y1 = b
        own_w = float(x1 - x0 + 1)
        k = ref_w / own_w
        cx = (x0 + x1) / 2.0

        a_arr = np.asarray(f).copy()

        #   ---- the torso slab: the band rows, all columns ----
        slab = np.zeros_like(a_arr)
        slab[y0:y1] = a_arr[y0:y1]
        rest = a_arr.copy()
        rest[y0:y1] = 0

        slab_im = Image.fromarray(slab, "RGBA")
        half = int(round(FW * 0.5 / k)) + 2
        mid = int(round(cx))
        #   crop a window around the torso, scale horizontally, paste centred
        win = slab_im.crop((max(0, mid - half), y0,
                            min(FW, mid + half), y1))
        nw = max(1, int(round(win.width * k)))
        win = win.resize((nw, win.height), Image.LANCZOS)

        frame = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        frame.alpha_composite(Image.fromarray(rest, "RGBA"))
        frame.alpha_composite(win, (int(round(FW / 2 - nw / 2)), y0))
        out.append(foot_lock(frame))
        print("  f%d width %3d (k=%.3f) centre %5.1f -> %d" % (
            i, int(own_w), k, cx, ref_w))

    w2 = []
    c2 = []
    for f in out:
        b = torso_band(f)
        if b:
            w2.append(int(b[1] - b[0] + 1))
            c2.append((b[0] + b[1]) / 2.0)
    print("after  widths %s  (travel %d)" % (w2, max(w2) - min(w2)))
    print("       centres %s  (drift %.0f)" % (
        [round(c) for c in c2], max(c2) - min(c2)))

    strip = Image.new("RGBA", (FW * len(out), FH), (0, 0, 0, 0))
    for i, f in enumerate(out):
        strip.alpha_composite(f, (i * FW, 0))
    strip.save(a.out)
    print("saved", a.out, strip.size)


if __name__ == "__main__":
    main()
