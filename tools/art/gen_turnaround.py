# -*- coding: utf-8 -*-
"""Generate a proper FOUR-VIEW character sheet: front / back / left / right.

## Why this differs from the earlier rows

Earlier passes produced "a row of walk poses seen from one angle". The user
wants the standard 3D-modelling turnaround: **four genuinely different sides of
the same character at rest** -

    正面 front   |  背面 back  |  左侧面 left profile  |  右侧面 right profile

Left and right must NOT be mirror images of each other: in a real turnaround the
arm nearest the camera swaps, the hair parting falls the other way, and the
scarf knot sits on the opposite side. Mirroring looks wrong the moment you
notice the details repeat.

## Layout

One image, four figures in a row, evenly spaced, identical scale:
    1  front  2  back  3  left profile  4  right profile

Orthographic style, arms hanging naturally, feet together, both feet flat.

Usage:
    python gen_turnaround.py --out turnaround.png
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import comfy_qwen as Q          # noqa: E402

REF = r"D:\AI WorkSpace\DeepseekSpace\WuxiaQDemo\_qwen_sprite1.png"

NEG = ("photo, realistic, 3d render, blur, gradient, soft shading, anti-aliasing, "
       "watermark, text, different characters, different clothes, different hair, "
       "background scenery, walking pose, legs apart, one leg lifted, action pose, "
       "three-quarter view, tilted view, perspective distortion")

BASE = ("pixel art character turnaround sheet, 16-bit JRPG style, crisp hard-edged "
        "pixel clusters, limited palette about 24 colors, no anti-aliasing, no blur. "
        "The SAME Chinese wuxia swordsman as the reference image: young adult male, "
        "long black hair in a high topknot, white layered hanfu robe, deep indigo scarf "
        "over the shoulders, wide indigo sleeves, silver-grey metal belt plate, dark boots. "
        "Flat cel shading, 3 tones per material, thick 1px black outline. "
        "Pure flat magenta background, nothing else in the frame. ")

PROMPT = BASE + (
    "Show the SAME character exactly FOUR times in one horizontal row, evenly spaced, "
    "identical scale, identical outfit, all standing at rest with both boots flat on "
    "the ground and both arms hanging naturally at the sides - no walking, no action pose. "
    "Orthographic character turnaround, like a 3D model reference sheet. "
    "The four figures are four DIFFERENT views of the same body, in this order: "
    "FIGURE 1 = FRONT view, facing the camera, full face visible. "
    "FIGURE 2 = BACK view, seen from directly behind, the back of the head and the back "
    "of the robe only, NO face visible at all. "
    "FIGURE 3 = LEFT PROFILE, the character turned 90 degrees so we see his left side; "
    "his nose points to the LEFT edge of the image, and the scarf knot sits on his left. "
    "FIGURE 4 = RIGHT PROFILE, the character turned 90 degrees the other way so we see "
    "his right side; his nose points to the RIGHT edge of the image, and the scarf knot "
    "sits on his right. "
    "IMPORTANT: figures 3 and 4 must be genuinely DIFFERENT sides of the body, not a "
    "mirrored copy - the near arm, the hair fall and the scarf knot must swap sides. "
    "Each figure is complete head to boots and does not overlap its neighbours."
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=311)
    ap.add_argument("--steps", type=int, default=25)
    ap.add_argument("--w", type=int, default=1920)
    ap.add_argument("--h", type=int, default=896)
    a = ap.parse_args()

    ref = Q.upload_image(REF) if os.path.exists(REF) else None
    wf = Q.build(PROMPT, NEG, a.w, a.h, a.steps, a.seed, 1.0, ref,
                 ref_resolution=1024)
    print("turnaround %dx%d seed=%d ref=%s" % (a.w, a.h, a.seed, ref), flush=True)
    imgs = Q.run(wf, out=a.out)
    print("IMAGES", imgs)


if __name__ == "__main__":
    main()
