# -*- coding: utf-8 -*-
"""Generate a real IDLE animation for the FRONT view only.

## What was wrong before

I shifted the whole sprite up/down by 1px and called it a breathing loop. That
is not an animation: nothing changes except position, so it reads as jitter.

A 2D idle needs **parts moving at different amounts**:
  - the chest rises, so the shoulders and scarf go up ~2px
  - the head settles, so it moves slightly less
  - the arms sway at the wrists with a small delay
  - the hem of the robe shifts a hair

## Approach

Ask the generator for a **short idle loop of the front view**: 4 frames of the
same standing character where breathing and weight shift are visible but he
never walks, never turns, never raises an arm.

Layout: one horizontal row of 4 figures, front view, same scale, magenta bg.
Only the FRONT row is produced; the other three directions stay as still frames
from the turnaround sheet.

Usage:
    python gen_idle.py --out idle_front.png
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import comfy_qwen as Q          # noqa: E402

REF = r"D:\AI WorkSpace\DeepseekSpace\WuxiaQDemo\_turnaround.png"

NEG = ("photo, realistic, 3d render, blur, gradient, soft shading, anti-aliasing, "
       "watermark, text, different characters, different clothes, different hair, "
       "background scenery, walking, stepping, legs apart, turning, side view, "
       "back view, arm raised, action pose")

BASE = ("pixel art sprite sheet, 16-bit JRPG style, crisp hard-edged pixel clusters, "
        "limited palette about 24 colors, no anti-aliasing, no blur. "
        "The SAME Chinese wuxia swordsman as the leftmost figure of the reference "
        "image: young adult male, long black hair in a high topknot, white layered "
        "hanfu robe, deep indigo scarf over the shoulders, wide indigo sleeves, "
        "silver-grey metal belt plate, dark boots. "
        "Flat cel shading, 3 tones per material, thick 1px black outline. "
        "Pure flat magenta background, nothing else in the frame. ")

PROMPT = BASE + (
    "Show the SAME character exactly FOUR times in one horizontal row, evenly spaced, "
    "identical scale, identical outfit, all in FRONT view facing the camera. "
    "These are four frames of a **standing IDLE breathing loop** - he is standing "
    "still, not walking, not talking, not turning. "
    "The feet NEVER move: both boots stay planted flat on the ground in all four "
    "frames, exactly the same position. Only the upper body moves: "
    "FRAME 1 = chest at neutral height, shoulders relaxed, arms hanging straight. "
    "FRAME 2 = chest lifted slightly as he inhales, shoulders and scarf raised about "
    "2 pixels, head a touch higher, hands swinging out about 1 pixel. "
    "FRAME 3 = chest at its highest, shoulders up, arms slightly away from the body. "
    "FRAME 4 = settling back down, shoulders dropping, arms returning to the body. "
    "The whole loop is subtle and calm - a wuxia swordsman standing at rest. "
    "Each figure complete head to boots and does not overlap its neighbours."
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=407)
    ap.add_argument("--steps", type=int, default=25)
    ap.add_argument("--w", type=int, default=1920)
    ap.add_argument("--h", type=int, default=896)
    a = ap.parse_args()

    ref = Q.upload_image(REF) if os.path.exists(REF) else None
    wf = Q.build(PROMPT, NEG, a.w, a.h, a.steps, a.seed, 1.0, ref,
                 ref_resolution=1024)
    print("idle front row %dx%d seed=%d" % (a.w, a.h, a.seed), flush=True)
    imgs = Q.run(wf, out=a.out)
    print("IMAGES", imgs)


if __name__ == "__main__":
    main()
