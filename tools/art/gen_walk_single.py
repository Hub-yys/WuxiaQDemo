# -*- coding: utf-8 -*-
"""Generate walk poses ONE AT A TIME - the model only ever has to draw one figure.

## Why this replaces the four-in-a-row approach

Six attempts at "draw four walk frames in one row" all produced the same defect:
the lifted leg was always the same leg. Both boots measured identical tone, so
nothing in the image told the model (or a viewer) that the far leg could be the
one in the air.

Asking for a single pose removes that failure mode entirely: there is one
figure, one instruction, no layout to keep consistent.

## Consistency is carried by the reference image

Every frame is generated with the approved idle as an image reference, and the
prompt pins the things that would otherwise drift:

    "identical character, identical outfit, identical pose except for the legs"

The legs are then re-aligned numerically afterwards (foot lock + width lock), so
even if the model puts the hips a pixel or two off, the final frames line up.

## Frame set

    walk_0  RIGHT leg lifted, knee bent, boot off the ground
    walk_1  RIGHT leg planted, both boots down
    walk_2  LEFT leg lifted and reaching forward
    walk_3  LEFT leg planted, both boots down

Usage:
    python gen_walk_single.py --frame 0 --out w0.png
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import comfy_qwen as Q          # noqa: E402

REF = r"D:\AI WorkSpace\DeepseekSpace\WuxiaQDemo\_turnaround_hd.png"

NEG = ("pixel art, 8-bit, 16-bit, limited palette, flat cel shading, hard black "
       "outline, cartoon, low resolution, blurry, watermark, text, signature, "
       "background scenery, floor, shadow on the floor, two characters, "
       "different character, different outfit, different hairstyle, "
       "front view, back view, both legs the same colour, legs merged into one shape")

BASE = ("High-quality 2D game character illustration, semi-realistic anime style, "
        "soft painterly rendering with smooth gradient shading. Individual hair "
        "strands with highlights, cloth folds with soft light and shadow. "
        "NO black outline. "
        "The SAME Chinese wuxia swordsman as the reference image: young adult male, "
        "long black hair in a high topknot, white hanfu robe, deep indigo scarf over "
        "the shoulders, wide indigo sleeves, silver-grey belt plate, dark boots. "
        "Keep his face, hairstyle, outfit and colours EXACTLY as in the reference. "
        "Pure flat magenta background (#FF00AA), nothing else in the frame. ")

VIEW = ("The character is seen in THREE-QUARTER view from the front-right, walking "
        "toward the RIGHT edge of the image, body turned about 30 degrees toward the "
        "viewer. Both legs are clearly visible and separated on screen: the NEAR leg "
        "(closer to the camera) is LIT and the FAR leg is slightly DARKER in shadow, "
        "so the two legs can always be told apart. ")

POSES = {
    0: ("ONE single figure only, standing on one leg. The FAR (right, darker) leg is "
        "LIFTED: it is bent at the knee and its boot is clearly OFF THE GROUND, "
        "hanging in the air. The NEAR (left, brighter) boot is planted flat on the "
        "ground and carries all his weight. Both arms hang naturally, the arm on the "
        "lifted-leg side swings slightly back."),
    1: ("ONE single figure only, standing on BOTH legs. Both boots are flat on the "
        "ground, the FAR (right, darker) boot having just landed slightly ahead of "
        "the near boot. Short stride, both knees almost straight, weight centred. "
        "Both arms hang naturally at his sides."),
    2: ("ONE single figure only, standing on one leg. The NEAR (left, brighter) leg "
        "is LIFTED AND REACHING FORWARD: the knee is raised and the boot is clearly "
        "OFF THE GROUND, stretched out in FRONT of his body. The FAR (right, darker) "
        "boot is planted flat on the ground carrying his weight. Both arms hang "
        "naturally, the arm on the lifted-leg side swings slightly forward."),
    3: ("ONE single figure only, standing on BOTH legs. Both boots are flat on the "
        "ground, the NEAR (left, brighter) boot having just landed slightly ahead of "
        "the far boot. Short stride, both knees almost straight, weight centred. "
        "Both arms hang naturally at his sides."),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frame", type=int, required=True, choices=[0, 1, 2, 3])
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--steps", type=int, default=30)
    ap.add_argument("--w", type=int, default=768)
    ap.add_argument("--h", type=int, default=1024)
    a = ap.parse_args()

    prompt = BASE + VIEW + POSES[a.frame] + (
        " Full body, head to boots, complete and not cropped, centred in the frame.")
    seed = a.seed if a.seed is not None else 1500 + a.frame * 37

    ref = Q.upload_image(REF) if os.path.exists(REF) else None
    wf = Q.build(prompt, NEG, a.w, a.h, a.steps, seed, 1.0, ref,
                 ref_resolution=1024)
    print("frame %d  %dx%d seed=%d" % (a.frame, a.w, a.h, seed), flush=True)
    imgs = Q.run(wf, out=a.out)
    print("IMAGES", imgs)


if __name__ == "__main__":
    main()
