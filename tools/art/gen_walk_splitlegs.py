# -*- coding: utf-8 -*-
"""Walk cycle where the two legs are told apart by *colour*, not by position.

## Why the previous attempts failed

Measured on the last render: the boot colour in frame 1 and frame 3 was
identical - RGB (54,41,59) vs (55,41,59). In a knife-edge side profile both legs
are drawn the same tone, so "the far leg lifts" and "the near leg lifts" produce
**pixel-identical images**. The model cannot express the difference, and the
viewer cannot see one either.

That is why frame 3 came out as "the same leg lifted again".

## The fix: make the far leg visibly darker

Every frame must show two clearly different tones:

    NEAR leg  - lit, same brightness as the robe highlights
    FAR leg   - in shadow, noticeably darker (at least 25% darker), cooler

Then "which leg is up" becomes readable. It also matches how real side-view
sprite art is drawn: the far limb is always shaded down so the silhouette reads.

The prompt states this as a hard requirement on every frame, and the negative
prompt forbids "both legs the same colour" / "legs merged into one shape".

## Frame order (what the user asked for)

    1  RIGHT (far) leg lifted
    2  RIGHT leg planted, both down
    3  LEFT (near) leg lifted and reaching FORWARD
    4  LEFT leg planted, both down

Usage:
    python gen_walk_splitlegs.py --out walk_split.png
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
       "background scenery, front view, back view, three-quarter view, "
       "same leg lifted twice, both legs the same colour, legs merged into one "
       "shape, hidden back leg, both boots on the ground in every frame")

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
    "spaced, identical scale. A WALK CYCLE in SIDE PROFILE, walking toward the "
    "RIGHT edge (nose points right). "
    "★★★ THE TWO LEGS ARE PAINTED IN DIFFERENT TONES - this is required. "
    "The NEAR leg (drawn in front, closer to the viewer) is LIT: its trousers and "
    "boot are the same bright grey-white as the highlights of his robe. "
    "The FAR leg (drawn behind, further away) is IN SHADOW: its trousers and boot "
    "are noticeably DARKER and cooler - at least 25 percent darker than the near "
    "leg, like a leg seen through the gap under the robe. "
    "This tonal difference must be obvious in every frame, so the viewer can always "
    "tell which leg is which. "
    "The four frames are consecutive keys of one cycle: "
    "FRAME 1 - the FAR (dark) leg is LIFTED: the bright near boot stands flat on "
    "the ground; the dark far leg is bent at the knee with its boot hanging in the "
    "air behind him, clearly off the floor and clearly darker than the near leg. "
    "FRAME 2 - the FAR leg has come DOWN: both boots are on the ground, the dark "
    "far boot landed just ahead of the bright near boot; short stride, knees "
    "nearly straight. "
    "FRAME 3 - the NEAR (bright) leg is LIFTED and reaching FORWARD: the DARK far "
    "boot is now the planted one standing on the floor; the BRIGHT near leg is "
    "off the ground and stretched out in front of him, its boot clearly in the air "
    "ahead of the body and clearly lighter than the planted dark leg. "
    "FRAME 4 - the NEAR leg has come DOWN: both boots on the ground, the bright "
    "near boot landed ahead of the dark far boot; short stride. "
    "So the leg that is in the air switches between frames 1 and 3 - frame 1 has "
    "the DARK leg up, frame 3 has the BRIGHT leg up. It must never be the same leg "
    "twice. "
    "Arms swing opposite to the legs. Each figure is complete head to boots and "
    "does not overlap its neighbours."
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=907)
    ap.add_argument("--steps", type=int, default=30)
    ap.add_argument("--w", type=int, default=1920)
    ap.add_argument("--h", type=int, default=896)
    a = ap.parse_args()

    ref = Q.upload_image(REF) if os.path.exists(REF) else None
    wf = Q.build(PROMPT, NEG, a.w, a.h, a.steps, a.seed, 1.0, ref,
                 ref_resolution=1024)
    print("split-tone legs %dx%d seed=%d" % (a.w, a.h, a.seed), flush=True)
    imgs = Q.run(wf, out=a.out)
    print("IMAGES", imgs)


if __name__ == "__main__":
    main()
