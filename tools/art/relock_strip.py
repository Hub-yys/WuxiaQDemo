# -*- coding: utf-8 -*-
"""Re-lock a walk strip so the HEAD also stays still, not just the feet.

## The defect the numbers show

After foot-locking, the boots sit on y=511 in every frame - but the top of the
head wanders:

    down   head top  24 .. 55   (31 px of vertical travel)
    up     head top   1 .. 36   (35 px)
    right  head top  20 .. 37   (17 px)

The body height therefore changes between frames, and at 10 fps that reads as
nodding / bobbing, not walking. Horizontal drift was never the problem (the head
centre only moved 3-7 px).

## Fix: two-point lock

For each frame measure **both** the lowest and the highest opaque row, then scale
that frame so head-to-foot span equals a fixed target, and translate so the foot
lands on the baseline. Scaling by the ratio `target_span / own_span` removes the
vertical breathing entirely while leaving the pose untouched.

Only after that is horizontal centring applied, on the waist band.

Usage:
    python relock_strip.py --src walk_down_hd.png --out walk_down_hd.png --frames 8
"""
import argparse
import os

import numpy as np
from PIL import Image

FW, FH = 384, 512
BASE_FOOT = FH - 1
TARGET_SPAN = 470        # head-to-foot pixels; leaves 40 px headroom


def frames_of(path, n):
    im = Image.open(path).convert("RGBA")
    w = im.width // n
    return [im.crop((i * w, 0, (i + 1) * w, im.height)) for i in range(n)], w


def span_and_centre(f):
    a = np.asarray(f)
    m = a[:, :, 3] > 8
    if not m.any():
        return None
    rows = np.where(m.any(axis=1))[0]
    top, bot = int(rows[0]), int(rows[-1])
    #   waist band centre - stable landmark that ignores a swung-out boot
    h = a.shape[0]
    band = m[int(h * 0.38):int(h * 0.55)]
    cols = np.where(band.any(axis=0))[0]
    if len(cols) == 0:
        cols = np.where(m.any(axis=0))[0]
    return top, bot, (cols[0] + cols[-1]) / 2.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--frames", type=int, default=8)
    ap.add_argument("--target", type=int, default=TARGET_SPAN)
    a = ap.parse_args()

    frames, fw = frames_of(a.src, a.frames)
    print("%s: %d frames of %dx%d" % (os.path.basename(a.src), len(frames),
                                      fw, frames[0].height))

    info = []
    for i, f in enumerate(frames):
        r = span_and_centre(f)
        if r is None:
            raise SystemExit("frame %d empty" % i)
        info.append(r)
        print("  f%d span=%d (top %d bot %d) centre=%.0f" % (
            i, r[1] - r[0] + 1, r[0], r[1], r[2]))

    out_frames = []
    for i, (f, (top, bot, cen)) in enumerate(zip(frames, info)):
        own = float(bot - top + 1)
        k = a.target / own
        #   scale around the frame centre so nothing is clipped
        w2 = max(1, int(round(f.width * k)))
        h2 = max(1, int(round(f.height * k)))
        sm = f.resize((w2, h2), Image.LANCZOS)

        #   recompute after scaling, then translate to the standard position
        r2 = span_and_centre(sm)
        if r2 is None:
            raise SystemExit("scaled frame %d empty" % i)
        t2, b2, c2 = r2

        cell = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        #   horizontal: waist centre to frame centre
        x = int(round(FW / 2 - c2))
        #   vertical: feet to the baseline
        y = BASE_FOOT - b2
        cell.alpha_composite(sm, (x, y))

        #   anything the shift pushed outside the frame gets clipped by
        #   alpha_composite, so re-centre once if the head was cut
        r3 = span_and_centre(cell)
        t3, b3, _c3 = r3
        if t3 < 0:
            g = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
            g.alpha_composite(cell, (0, -t3))
            cell = g
        out_frames.append(cell)
        print("  f%d scale=%.3f -> span %d" % (i, k, r3[1] - r3[0] + 1))

    out = Image.new("RGBA", (FW * len(out_frames), FH), (0, 0, 0, 0))
    for i, f in enumerate(out_frames):
        out.alpha_composite(f, (i * FW, 0))
    out.save(a.out)
    print("saved", a.out, out.size)

    print("--- verify ---")
    tops, bots = [], []
    for i, f in enumerate(out_frames):
        r = span_and_centre(f)
        tops.append(r[0])
        bots.append(r[1])
        print("  f%d top=%d foot=%d span=%d" % (i, r[0], r[1], r[1] - r[0] + 1))
    print("  head-top range: %d..%d  (jitter %d px)" % (
        min(tops), max(tops), max(tops) - min(tops)))
    print("  foot range:     %d..%d  (jitter %d px)" % (
        min(bots), max(bots), max(bots) - min(bots)))


if __name__ == "__main__":
    main()
