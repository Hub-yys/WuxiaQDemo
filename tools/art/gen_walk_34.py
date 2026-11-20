# -*- coding: utf-8 -*-
"""Right-walk cycle in THREE-QUARTER view - where leg alternation is visible.

## Why three-quarter instead of pure side

In a knife-edge side profile the two legs occupy the same pixels; measured boot
colour was RGB (54,41,59) in frame 1 and (55,41,59) in frame 3 - identical. So
"lift the right leg" and "lift the left leg" are literally the same image, and
five generation attempts all collapsed into one leg waving.

At 3/4 view the legs are separated horizontally on screen, so the model has
somewhere to put the "other" leg. That is the whole reason for this angle.

## Frame order (as requested)

    1  RIGHT leg lifted          (right = the far/back leg in this angle)
    2  RIGHT leg planted         (both boots down, right slightly forward)
    3  LEFT leg lifted, reaching FORWARD (left = the near/front leg)
    4  LEFT leg planted          (both boots down, left forward)

## Consistency aids

* Explicitly names which leg is nearest the camera and asks for a tonal split
  (near leg lit, far leg shaded) so the two are never confusable.
* Negative prompt forbids the pure profile and the merged-leg silhouette.

Usage:
    python gen_walk_34.py --out walk_34.png
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import comfy_qwen as Q          # noqa: E402

REF = r"D:\AI WorkSpace\DeepseekSpace\WuxiaQDemo\_turnaround_hd.png"

NEG = ("pixel art, 8-bit, 16-bit, limited palette, flat cel shading, hard black "
       "outline, thick outline, cartoon, low resolution, blurry, watermark, text, "
       "different characters, different outfits, different hairstyles, "
       "background scenery, pure side profile, exact 90 degree view, "
       "front view, back view, both legs the same colour, legs merged into one "
       "shape, same leg lifted twice, both boots on the ground in every frame")

BASE = ("High-quality 2D game character illustration, semi-realistic anime style, "
        "soft painterly rendering with smooth gradient shading and rich tonal range. "
        "Individual hair strands with highlights, cloth folds with soft light and "
        "shadow. NO black outline. "
        "The SAME Chinese wuxia swordsman as the reference image: young adult male, "
        "long black hair in a high topknot, white hanfu robe, deep indigo scarf, "
        "wide indigo sleeves, silver-grey belt plate, dark boots. "
        "Pure flat magenta background (#FF00AA). ")

PROMPT = BASE + (
    "Show the SAME character exactly FOUR times in one horizontal row, evenly "
    "spaced, identical scale. A WALK CYCLE seen in THREE-QUARTER view from the "
    "front-right: the character walks toward the RIGHT edge of the image, and his "
    "body is turned about 30 degrees toward the viewer, so we see his face in "
    "three-quarter, his chest partly toward us, BOTH legs clearly visible and "
    "separated on screen - the near leg (the one closer to the camera, on the left "
    "of his body) and the far leg (further away, on the right). "
    "The near leg is LIT, the far leg is slightly DARKER and in shadow - keep that "
    "tonal difference in every frame so the two legs are never confusable. "
    "The four frames are consecutive keys of one walk cycle: "
    "FRAME 1 - THE FAR (right) LEG IS LIFTED: the near boot stands flat on the "
    "ground, the far leg is bent at the knee with its boot clearly off the floor, "
    "hanging behind and to the right of the body. "
    "FRAME 2 - THE FAR LEG COMES DOWN: both boots are on the ground, the far boot "
    "having landed slightly ahead; short stride, both knees nearly straight. "
    "FRAME 3 - THE NEAR (left) LEG IS LIFTED AND REACHING FORWARD: the far boot is "
    "now the planted one, and the near leg is off the ground, knee raised, its boot "
    "swinging out in FRONT of the body. "
    "FRAME 4 - THE NEAR LEG COMES DOWN: both boots on the ground again, the near "
    "boot landed ahead; short stride. "
    "The leg that is in the air MUST switch between frame 1 and frame 3: frame 1 "
    "has the FAR leg up, frame 3 has the NEAR leg up. Never the same leg twice. "
    "Arms swing opposite to the legs. Each figure is complete head to boots and "
    "does not overlap its neighbours."
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=1013)
    ap.add_argument("--steps", type=int, default=30)
    ap.add_argument("--w", type=int, default=1920)
    ap.add_argument("--h", type=int, default=896)
    a = ap.parse_args()

    ref = Q.upload_image(REF) if os.path.exists(REF) else None
    wf = Q.build(PROMPT, NEG, a.w, a.h, a.steps, a.seed, 1.0, ref,
                 ref_resolution=1024)
    print("3/4 walk %dx%d seed=%d" % (a.w, a.h, a.seed), flush=True)
    imgs = Q.run(wf, out=a.out)
    print("IMAGES", imgs)


if __name__ == "__main__":
    main()
