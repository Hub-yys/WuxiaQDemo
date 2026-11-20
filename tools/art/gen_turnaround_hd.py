# -*- coding: utf-8 -*-
"""Four-view turnaround in **2D HD painterly** style (not pixel art).

## What made the previous turnaround look like pixel art

The old prompt contained, verbatim:

    "pixel art character turnaround sheet, 16-bit JRPG style,
     crisp hard-edged pixel clusters, limited palette about 24 colors"
    "Flat cel shading, 3 tones per material, thick 1px black outline"

That is a cartoon/pixel specification. The model obeyed it, so no amount of
upscaling or resampling could rescue the result - the style was baked in at
generation time.

Measured on the reference portrait (shenqingya.png, genuine 2D HD paint):

    adjacent-pixel colour delta   p50 = 0   p90 = 38   hard jumps 6.9%

## What this prompt asks for instead

    soft painterly rendering          (brush-like gradients, not flat fills)
    individual hair strands           (not a solid hair mass)
    soft cloth folds with light       (not a single outline stroke)
    no black outline                  (silhouette carried by colour, not line)
    semi-realistic anime illustration (splash-art density)

The negative prompt explicitly forbids the pixel/cel vocabulary so the model
cannot fall back into it.

## Layout

One row, four figures, identical scale and outfit:
    1 FRONT   2 BACK   3 LEFT PROFILE   4 RIGHT PROFILE

Usage:
    python gen_turnaround_hd.py --out turnaround_hd.png
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import comfy_qwen as Q          # noqa: E402

REF = r"D:\AI WorkSpace\DeepseekSpace\WuxiaQDemo\godot\assets\portrait\shenqingya.png"

#   ★ 明确禁止像素画/赛璐璐那一套词汇
NEG = ("pixel art, 8-bit, 16-bit, limited palette, flat cel shading, hard black "
       "outline, thick outline, cartoon, low resolution, dithered, color banding, "
       "blurry, jpeg artifacts, watermark, text, signature, "
       "different characters, different outfits, different hairstyles, "
       "background scenery, walking pose, legs apart, action pose, "
       "three-quarter view, perspective distortion, cropped, cut off")

BASE = ("High-quality 2D game character illustration, semi-realistic anime style, "
        "soft painterly rendering with smooth gradient shading and rich tonal range. "
        "Paint with visible brush-like softness: individual hair strands with "
        "highlights, cloth folds rendered with soft light and shadow rather than "
        "outlines, subtle skin shading, metal with soft specular falloff. "
        "NO black outline around the character; the silhouette is defined by colour "
        "and value only. Full body, head to boots, both feet flat on the ground. "
        "The SAME Chinese wuxia swordsman as the reference image: young adult male, "
        "long black hair in a high topknot, white layered hanfu robe, deep indigo "
        "scarf over the shoulders, wide indigo sleeves, silver-grey metal belt plate, "
        "dark boots. Keep his face, hairstyle, outfit design and colour scheme "
        "identical to the reference. "
        "Pure flat magenta background (#FF00AA), nothing else in the frame. ")

PROMPT = BASE + (
    "Show the SAME character exactly FOUR times in one horizontal row, evenly "
    "spaced, identical scale, identical outfit, all standing at rest with both "
    "boots flat on the ground and both arms hanging naturally at the sides. "
    "Orthographic character turnaround, like a model reference sheet. "
    "FIGURE 1 = FRONT view, facing the camera, full face visible. "
    "FIGURE 2 = BACK view, seen from directly behind, the back of the head and the "
    "back of the robe only, NO face visible at all. "
    "FIGURE 3 = LEFT PROFILE, turned 90 degrees so we see his left side; his nose "
    "points to the LEFT edge of the image, the scarf knot sits on his left. "
    "FIGURE 4 = RIGHT PROFILE, turned the other way; his nose points to the RIGHT "
    "edge, the scarf knot sits on his right. "
    "Figures 3 and 4 must be genuinely DIFFERENT sides of the body, not a mirrored "
    "copy - the near arm, the hair fall and the scarf knot must swap sides. "
    "Each figure is complete head to boots and does not overlap its neighbours."
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=523)
    ap.add_argument("--steps", type=int, default=28)
    ap.add_argument("--w", type=int, default=1920)
    ap.add_argument("--h", type=int, default=896)
    a = ap.parse_args()

    ref = Q.upload_image(REF) if os.path.exists(REF) else None
    wf = Q.build(PROMPT, NEG, a.w, a.h, a.steps, a.seed, 1.0, ref,
                 ref_resolution=1024)
    print("HD turnaround %dx%d seed=%d ref=%s" % (a.w, a.h, a.seed, ref), flush=True)
    imgs = Q.run(wf, out=a.out)
    print("IMAGES", imgs)


if __name__ == "__main__":
    main()
