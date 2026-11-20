# -*- coding: utf-8 -*-
"""Amplify the existing arm swing of a front-view strip to match the side view.

## The measurement

Sleeve-centre travel across 8 frames:

    side view (accepted)   x-travel 31 px   y-travel 29 px
    front view             x-travel 14 px   y-travel  9 px

So the front view DOES have an arm swing - H3 drew it - it is just about half
the amplitude of the side view. The fix is not to synthesise new arms (that
produced visible seams) but to **amplify what is already there**.

## Method

The sleeve is isolated as its own layer by colour (deep indigo against the white
robe), then each frame's sleeve is re-placed at a target offset that follows the
original swing scaled up. Because the sleeve keeps its exact pixels, there is no
seam - only its position changes.

    target_offset = original_offset * gain

with gain chosen so the travel matches the side view's 31 px.

Usage:
    python amplify_arm_swing.py --src _wf6_locked.png --out _wf6_arms2.png \
        --gain 2.2
"""
import argparse

import numpy as np
from PIL import Image

FW, FH = 384, 512
BASE_FOOT = FH - 1


def frames_of(path, n=8):
    im = Image.open(path).convert("RGBA")
    w = im.width // n
    return [im.crop((i * w, 0, (i + 1) * w, im.height)) for i in range(n)]


def sleeve_mask(f):
    """Deep-indigo sleeve pixels: high blue, low red, above the hem."""
    a = np.asarray(f)
    r = a[:, :, 0].astype(np.int16)
    g = a[:, :, 1].astype(np.int16)
    b = a[:, :, 2].astype(np.int16)
    m = (a[:, :, 3] > 40) & (b > 70) & (b - r > 30) & (r < 110)
    #   sleeves live between the shoulder and the hem, not on the legs
    h = a.shape[0]
    band = np.zeros_like(m)
    band[int(h * 0.20):int(h * 0.62)] = True
    return m & band


def sleeve_centre(f):
    m = sleeve_mask(f)
    cols = np.where(m.any(axis=0))[0]
    if len(cols) == 0:
        return None
    return (cols[0] + cols[-1]) / 2.0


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
    ap.add_argument("--gain", type=float, default=2.2)
    a = ap.parse_args()

    frames = frames_of(a.src, a.frames)
    cs = [sleeve_centre(f) for f in frames]
    valid = [c for c in cs if c is not None]
    if not valid:
        raise SystemExit("no sleeve found - check the colour test")
    mean = float(np.mean(valid))
    print("sleeve centres %s" % [round(c) if c else None for c in cs])
    print("travel before: %.0f px" % (max(valid) - min(valid)))

    out = []
    for i, f in enumerate(frames):
        c = cs[i]
        if c is None:
            out.append(f)
            continue
        #   amplify the departure from the mean position
        shift = int(round((c - mean) * (a.gain - 1.0)))
        if shift == 0:
            out.append(f)
            continue

        #   move ONLY the sleeve pixels; everything else stays put
        m = sleeve_mask(f)
        a_arr = np.asarray(f).copy()
        sleeve = np.zeros_like(a_arr)
        sleeve[m] = a_arr[m]
        rest = a_arr.copy()
        rest[m] = 0

        sv = Image.fromarray(sleeve, "RGBA")
        frame = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        frame.alpha_composite(Image.fromarray(rest, "RGBA"))
        frame.alpha_composite(sv, (shift, 0))
        out.append(foot_lock(frame))
        print("  f%d sleeve centre %5.0f -> shift %+d px" % (i, c, shift))

    cs2 = [sleeve_centre(f) for f in out]
    v2 = [c for c in cs2 if c is not None]
    print("travel after : %.0f px  (gain %.1f)" % (max(v2) - min(v2), a.gain))

    strip = Image.new("RGBA", (FW * len(out), FH), (0, 0, 0, 0))
    for i, f in enumerate(out):
        strip.alpha_composite(f, (i * FW, 0))
    strip.save(a.out)
    print("saved", a.out, strip.size)


if __name__ == "__main__":
    main()
