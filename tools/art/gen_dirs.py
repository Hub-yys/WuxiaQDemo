# -*- coding: utf-8 -*-
"""Generate real SIDE and BACK rows (the earlier sheet faked them by mirroring).

## Why

`merge_sheets.py` previously produced `left`/`right` by mirroring the front row
and `up` by painting the face hair-coloured. That is why walking left/right
showed a front-facing body and walking up showed a front body with a dark head.

The engine's row order is fixed: 0=down, 1=left, 2=right, 3=up. The art must
match it: down = front, left/right = profile, up = back.

## Rows generated here

    side  : 4 walk poses, facing LEFT (the right row mirrors it)
    back  : 4 walk poses, seen from behind

Both use the approved sprite as reference so the character stays identical.

Usage:
    python gen_dirs.py --row side --out side_raw.png
    python gen_dirs.py --row back --out back_raw.png
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import comfy_qwen as Q          # noqa: E402

REF = r"D:\AI WorkSpace\DeepseekSpace\WuxiaQDemo\_qwen_sprite1.png"

NEG = ("photo, realistic, 3d render, blur, gradient, soft shading, anti-aliasing, "
       "watermark, text, multiple characters, different characters, different clothes, "
       "different hair, background scenery, front view, facing camera, visible face")

BASE = ("pixel art sprite sheet, 16-bit JRPG style, crisp hard-edged pixel clusters, "
        "limited palette about 24 colors, no anti-aliasing, no blur, no gradient. "
        "The SAME Chinese wuxia swordsman as the reference image: young adult male, "
        "long black hair in a high topknot, white layered hanfu robe, deep indigo scarf "
        "over the shoulders, wide indigo sleeves, silver-grey metal belt plate, dark boots. "
        "Flat cel shading, 3 tones per material, thick 1px black outline. "
        "Pure flat magenta background, nothing else in the frame. ")

ROWS = {
    "side": (
        "Show the SAME character 4 times in ONE horizontal row, evenly spaced, left to "
        "right, identical scale and identical outfits - 4 frames of a WALK CYCLE. "
        "CRITICAL: every figure is a PURE SIDE PROFILE facing LEFT (the character's nose "
        "points to the left edge of the image). We see one eye, one ear, one shoulder; "
        "the far arm and far leg are mostly hidden behind the near ones. "
        "Do NOT show a front view. Do NOT show a three-quarter view. "
        "IMPORTANT: the LEGS must visibly change pose, with a WIDE stride - "
        "in frame 1 the near leg is stretched far forward with the boot lifted high, "
        "in frame 3 the far leg is stretched far forward - the gap between the two "
        "boots must change dramatically from frame to frame. Do NOT keep the legs "
        "in the same position. Arms swing opposite to the legs. "
        "Frame poses: (1) near leg far forward and lifted, far leg back; "
        "(2) legs crossing, boots close, body rising; (3) far leg far forward and "
        "lifted, near leg back; (4) legs crossing, boots close, body highest. "
        "Each figure complete head to boots, not overlapping its neighbours."
    ),
    "back": (
        "Show the SAME character 4 times in ONE horizontal row, evenly spaced, left to "
        "right, identical scale and identical outfits - 4 frames of a WALK CYCLE. "
        "CRITICAL: every figure is seen from DIRECTLY BEHIND (the back of the head, the "
        "back of the robe, the backs of the boots). NO face, no eyes, no nose, no mouth "
        "visible anywhere. Do NOT show a front view or a profile. "
        "The long black hair hangs down the back over the white robe. "
        "IMPORTANT: the LEGS must visibly change pose, with a WIDE stride - "
        "frame 1 left boot far forward and lifted, frame 3 right boot far forward "
        "and lifted, frames 2 and 4 with the boots close together. The gap between "
        "boots must change dramatically. Do NOT keep the legs identical. "
        "Frame poses: (1) left leg far forward and lifted; (2) boots close, body "
        "rising; (3) right leg far forward and lifted; (4) boots close, highest. "
        "Each figure complete head to boots, not overlapping its neighbours."
    ),
}
COUNT = 4


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--row", required=True, choices=sorted(ROWS))
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=31)
    ap.add_argument("--steps", type=int, default=25)
    ap.add_argument("--ref", default=REF)
    a = ap.parse_args()

    prompt = BASE + ROWS[a.row]
    w, h = 1536, 768
    ref = Q.upload_image(a.ref) if a.ref and os.path.exists(a.ref) else None
    wf = Q.build(prompt, NEG, w, h, a.steps, a.seed, 1.0, ref, ref_resolution=1024)
    print("row=%s canvas=%dx%d ref=%s" % (a.row, w, h, ref), flush=True)
    imgs = Q.run(wf, out=a.out)
    print("IMAGES", imgs)


if __name__ == "__main__":
    main()
