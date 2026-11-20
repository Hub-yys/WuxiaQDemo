# -*- coding: utf-8 -*-
"""Right-walk cycle where the TWO LEGS ALTERNATE in the order the user specified.

## The requirement, in the user's words

    抬右腿 -> 放下 -> 抬左腿伸向前 -> 放下 -> 循环

So the four frames are:

    1  RIGHT leg lifted (knee bent, boot off the ground behind/under the body)
    2  RIGHT leg planted (both boots on the ground, right slightly ahead)
    3  LEFT  leg lifted and reaching FORWARD (boot clearly out in front, in the air)
    4  LEFT  leg planted (both boots down, left now ahead)

The previous version failed because only ONE leg ever moved: the near leg stayed
planted in all four frames while the far leg swung, so it read as "one leg
waving", not walking.

## How the prompt forces alternation

* Name the legs explicitly as NEAR (the one drawn in front, lighter) and FAR
  (the one drawn behind, darker), and state which one is off the ground per
  frame.
* Require a visible tonal difference between the two legs, so the viewer can
  tell which is which - a knife-edge profile makes both legs the same colour and
  the alternation becomes invisible.
* Require that the two boots are never in the same place twice in a row.

Usage:
    python gen_walk_alt_hd.py --out walk_right_alt.png
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import comfy_qwen as Q          # noqa: E402

REF = r"D:\AI WorkSpace\DeepseekSpace\WuxiaQDemo\_turnaround_hd.png"

NEG = ("pixel art, 8-bit, 16-bit, limited palette, flat cel shading, hard black "
       "outline, thick outline, cartoon, low resolution, dithered, color banding, "
       "blurry, jpeg artifacts, watermark, text, signature, "
       "different characters, different outfits, different hairstyles, "
       "background scenery, front view, back view, three-quarter view, "
       "same leg moving in every frame, legs merged into one shape, "
       "both boots touching the ground in every frame, standing still")

BASE = ("High-quality 2D game character illustration, semi-realistic anime style, "
        "soft painterly rendering with smooth gradient shading and rich tonal range. "
        "Individual hair strands with highlights, cloth folds rendered with soft "
        "light and shadow rather than outlines, subtle skin shading. "
        "NO black outline around the character; the silhouette is defined by colour "
        "and value only. "
        "The SAME Chinese wuxia swordsman as the reference image: young adult male, "
        "long black hair in a high topknot, white layered hanfu robe, deep indigo "
        "scarf, wide indigo sleeves, silver-grey metal belt plate, dark boots. "
        "Pure flat magenta background (#FF00AA), nothing else in the frame. ")

PROMPT = BASE + (
    "Show the SAME character exactly FOUR times in one horizontal row, evenly "
    "spaced, identical scale and identical outfit. This is a WALK CYCLE in SIDE "
    "PROFILE, the character walking toward the RIGHT edge of the image (his nose "
    "points right). "
    "★★★ THE TWO LEGS MUST TAKE TURNS. Read this carefully - this is the whole "
    "point of the image. There is a NEAR leg (drawn in front of the body, caught by "
    "the light, LIGHTER in tone) and a FAR leg (drawn behind the body, in shadow, "
    "visibly DARKER). Painting them in different tones is required so the viewer "
    "can tell which leg is which. "
    "The four frames show this exact sequence: "
    "FRAME 1 - THE FAR LEG IS LIFTED: the near boot is planted flat on the ground "
    "under the body; the FAR leg is off the ground behind him, knee bent, the far "
    "boot hanging in the air well clear of the floor. "
    "FRAME 2 - THE FAR LEG COMES DOWN: both boots are now on the ground, the far "
    "boot having just landed slightly ahead of the near boot. The stride is short "
    "and both knees are almost straight. "
    "FRAME 3 - THE NEAR LEG IS LIFTED AND REACHES FORWARD: the far boot is now the "
    "planted one under the body; the NEAR leg is off the ground and stretched out "
    "in FRONT of him, the near boot clearly in the air ahead of the body. "
    "FRAME 4 - THE NEAR LEG COMES DOWN: both boots on the ground again, the near "
    "boot having landed ahead of the far boot. Short stride, knees nearly straight. "
    "So across the four frames the legs swap which one is in the air: FAR is lifted "
    "in frame 1, NEAR is lifted in frame 3. Never let the same leg be the lifted one "
    "in both halves of the cycle. "
    "Arms swing opposite to the legs. Each figure is complete head to boots and does "
    "not overlap its neighbours."
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=811)
    ap.add_argument("--steps", type=int, default=28)
    ap.add_argument("--w", type=int, default=1920)
    ap.add_argument("--h", type=int, default=896)
    a = ap.parse_args()

    ref = Q.upload_image(REF) if os.path.exists(REF) else None
    wf = Q.build(PROMPT, NEG, a.w, a.h, a.steps, a.seed, 1.0, ref,
                 ref_resolution=1024)
    print("alternating legs %dx%d seed=%d" % (a.w, a.h, a.seed), flush=True)
    imgs = Q.run(wf, out=a.out)
    print("IMAGES", imgs)


if __name__ == "__main__":
    main()
