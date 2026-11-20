# -*- coding: utf-8 -*-
"""Generate walk / run animation frames with the local Qwen-Image model.

## The problem with the current sheet

`player_shenqingya.png` is 4 directions x 4 frames, but every frame contains the
**same** idle pose - there is no animation. `verify_player_sheet.gd` passes
because it only checks dimensions and animation *groups*, not that the pixels
differ.

## Approach

Ask the model for a **row of keyframe poses** in one image (it keeps the
character consistent much better than N separate runs), key out the backdrop,
slice into cells, then align each cell by its feet and bounding box so the
frames do not jitter.

    idle  : 1 pose
    walk  : 4 poses (contact / down / passing / up)
    run   : 6 poses

Every request uses the approved sprite as the reference image so the character
stays identical across rows.

Usage:
    python gen_anim.py --row walk --out walk_raw.png
    python gen_anim.py --row run  --out run_raw.png
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import comfy_qwen as Q          # noqa: E402

REF = r"D:\AI WorkSpace\DeepseekSpace\WuxiaQDemo\_qwen_sprite1.png"

NEG = ("photo, realistic, 3d render, blur, gradient, soft shading, "
       "anti-aliasing, watermark, text, multiple characters, different characters, "
       "different clothes, different hair, background scenery")

BASE = ("pixel art sprite sheet, 16-bit JRPG style, crisp hard-edged pixel clusters, "
        "limited palette about 24 colors, no anti-aliasing, no blur, no gradient. "
        "The SAME Chinese wuxia swordsman as the reference image: young adult male, "
        "long black hair in a high topknot, white layered hanfu robe, deep indigo scarf "
        "over the shoulders, wide indigo sleeves, silver-grey metal belt plate, dark boots. "
        "Flat cel shading, 3 tones per material, thick 1px black outline. "
        "Pure flat magenta background, nothing else in the frame. ")

ROWS = {
    "walk": (
        "Show the SAME character {n} times in ONE horizontal row, evenly spaced, "
        "left to right, all at identical scale and identical outfits - these are "
        "{n} frames of a WALK CYCLE seen from the front, walking toward the viewer. "
        "IMPORTANT: the LEGS must visibly change pose between frames, with a wide "
        "stride - the knees bend, the feet lift off the ground, and the gap between "
        "the two legs changes clearly from frame to frame. Do NOT draw the legs in "
        "the same position every time. "
        "Frame poses in order: (1) LEFT leg swung far forward and lifted, right leg "
        "planted behind, body lowest; (2) legs crossing under the body, both boots "
        "close together, body rising; (3) RIGHT leg swung far forward and lifted, "
        "left leg planted behind, body lowest; (4) legs crossing again, both boots "
        "close together, body at its highest. "
        "Arms swing opposite to the legs. "
        "Side view is NOT wanted - keep facing the camera in every frame. "
        "Each figure is complete head to boots and does not overlap its neighbours."
    ),
    "run": (
        "Show the SAME character {n} times in ONE horizontal row, evenly spaced, "
        "left to right, all at identical scale and identical outfits - these are "
        "{n} frames of a RUN CYCLE seen from the front, running toward the viewer. "
        "Frame poses in order: (1) big stride left leg forward; (2) left leg pushing off, "
        "body low; (3) airborne, both legs bent under; (4) big stride right leg forward; "
        "(5) right leg pushing off, body low; (6) airborne, both legs bent under. "
        "Side view is NOT wanted - keep facing the camera in every frame. "
        "Each figure is complete head to boots and does not overlap its neighbours."
    ),
}
COUNTS = {"walk": 4, "run": 6}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--row", required=True, choices=sorted(ROWS))
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--steps", type=int, default=25)
    ap.add_argument("--ref", default=REF)
    a = ap.parse_args()

    n = COUNTS[a.row]
    prompt = BASE + ROWS[a.row].format(n=n)
    #   a wide canvas so the row is not squeezed
    w, h = 1536, 768

    ref = Q.upload_image(a.ref) if a.ref and os.path.exists(a.ref) else None
    wf = Q.build(prompt, NEG, w, h, a.steps, a.seed, 1.0, ref, ref_resolution=1024)
    print("row=%s frames=%d canvas=%dx%d ref=%s" % (a.row, n, w, h, ref), flush=True)
    imgs = Q.run(wf, out=a.out)
    print("IMAGES", imgs)


if __name__ == "__main__":
    main()
