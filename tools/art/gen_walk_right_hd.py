# -*- coding: utf-8 -*-
"""Right-facing walk cycle in **HD painterly** style (matches the turnaround).

## The style rule that matters

The prompt must NOT contain the pixel/cel vocabulary (`pixel art`, `flat cel
shading`, `1px black outline`, `limited palette`). Those words produced the
earlier blocky result. Everything here asks for soft painterly rendering with
no outline, matching `gen_turnaround_hd.py`.

## Walk needs alternating legs in profile

A profile view hides the far leg, so a single generated frame cannot show the
swap. The prompt therefore spells out, frame by frame, **which foot is planted
and which is in the air** - that is the information that makes a walk read as a
walk rather than "legs apart".

    1 CONTACT  front heel strikes, back toe still down, hips lowest
    2 DOWN     weight over the front boot, back leg bent and lifted
    3 PASSING  lifted leg swings through under the hip, hips highest
    4 UP       leg reaches forward to become the next front leg

Usage:
    python gen_walk_right_hd.py --out walk_right_hd.png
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
       "both feet flat in every frame, legs splayed sideways, standing still, "
       "legs merged into one shape, hidden back leg, legs overlapping, knife-edge profile")

BASE = ("High-quality 2D game character illustration, semi-realistic anime style, "
        "soft painterly rendering with smooth gradient shading and rich tonal range. "
        "Individual hair strands with highlights, cloth folds rendered with soft "
        "light and shadow rather than outlines, subtle skin shading, metal with "
        "soft specular falloff. NO black outline around the character; the "
        "silhouette is defined by colour and value only. "
        "The SAME Chinese wuxia swordsman as the reference image: young adult male, "
        "long black hair in a high topknot, white layered hanfu robe, deep indigo "
        "scarf over the shoulders, wide indigo sleeves, silver-grey metal belt "
        "plate, dark boots. Keep face, hairstyle, outfit and colours identical. "
        "Pure flat magenta background (#FF00AA), nothing else in the frame. ")

PROMPT = BASE + (
    "Show the SAME character exactly FOUR times in one horizontal row, evenly "
    "spaced, identical scale and identical outfit. This is a WALK CYCLE seen in "
    "SIDE PROFILE, the character walking toward the RIGHT edge of the image - his "
    "nose points right. "
    "★★★ THE MOST IMPORTANT RULE: **BOTH LEGS MUST BE VISIBLE IN EVERY FRAME.** "
    "The near leg is drawn in front, the FAR leg is visible BEHIND it and is drawn "
    "in a slightly darker tone so the two legs can be told apart. In every single "
    "frame there must be a clear GAP between the two boots - they must never merge "
    "into one shape. The two legs must be in OPPOSITE positions: when the near boot "
    "is forward the far boot is back, and vice versa. "
    "These are four consecutive keyframes of ONE cycle, not four separate poses: "
    "FRAME 1: near boot forward and heel-striking, FAR boot behind with the toe "
    "down - a wide open stride, the gap between the boots is at its LARGEST. "
    "FRAME 2: the near boot is planted under the hips, the FAR leg has lifted and "
    "swung forward past it - the boots are close but the far boot is clearly higher "
    "and still separate. "
    "FRAME 3: FAR boot forward and heel-striking, NEAR boot behind with the toe "
    "down - again a wide open stride, the mirror of frame 1. "
    "FRAME 4: the far boot planted under the hips, the NEAR leg lifted and swinging "
    "forward past it - the mirror of frame 2. "
    "Arms swing opposite to the legs and are also clearly separate from the body. "
    "Each figure is complete head to boots and does not overlap its neighbours."
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=631)
    ap.add_argument("--steps", type=int, default=28)
    ap.add_argument("--w", type=int, default=1920)
    ap.add_argument("--h", type=int, default=896)
    a = ap.parse_args()

    ref = Q.upload_image(REF) if os.path.exists(REF) else None
    wf = Q.build(PROMPT, NEG, a.w, a.h, a.steps, a.seed, 1.0, ref,
                 ref_resolution=1024)
    print("walk right HD %dx%d seed=%d" % (a.w, a.h, a.seed), flush=True)
    imgs = Q.run(wf, out=a.out)
    print("IMAGES", imgs)


if __name__ == "__main__":
    main()
