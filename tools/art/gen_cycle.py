# -*- coding: utf-8 -*-
"""Generate a walk/run cycle using ANIMATION keyframe terminology.

## What went wrong before

Earlier prompts said things like "left leg forward, right leg back". The model
produced four near-identical poses: both legs splayed to one side, no planted
foot, no lifted foot. It reads as "standing with legs apart", not walking.

The reason: **walking is not "legs apart"**. A walk cycle is defined by which
foot carries weight and where the body's mass is. Without that, the model has no
idea what changes between frames.

## The vocabulary that works

Standard 4-key walk (Disney/Williams cycle):

    1. CONTACT   front heel strikes, back toe still on the ground,
                 body at its LOWEST, arms at maximum swing
    2. DOWN      weight fully on the front foot, back leg bends and lifts,
                 body still low
    3. PASSING   back leg swings through directly under the hip,
                 body at its HIGHEST, arms near neutral
    4. UP        body rising, back leg reaching forward to become the
                 next front leg

Run cycle is the same but with an AIRBORNE phase and much bigger arm drive.

## What this file does

Each frame is described with: which foot is planted, which is lifted, the
height of the hips, and the arm opposition. That is the information the model
was missing.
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
       "different hair, background scenery, both feet flat on the ground in every frame, "
       "legs splayed sideways, standing still")

BASE = ("pixel art sprite sheet, 16-bit JRPG style, crisp hard-edged pixel clusters, "
        "limited palette about 24 colors, no anti-aliasing, no blur, no gradient. "
        "The SAME Chinese wuxia swordsman as the reference image: young adult male, "
        "long black hair in a high topknot, white layered hanfu robe, deep indigo scarf "
        "over the shoulders, wide indigo sleeves, silver-grey metal belt plate, dark boots. "
        "Flat cel shading, 3 tones per material, thick 1px black outline. "
        "Pure flat magenta background, nothing else in the frame. ")

#   Each entry is (frame label, description). The descriptions use real
#   animation keyframe language so the model knows what actually changes.
WALK_KEYS = [
    ("CONTACT",
     "The front boot has just struck the ground heel-first and is fully "
     "planted; the back boot is behind the body with only the TOE touching, "
     "the heel lifted high. The hips are at their LOWEST point of the cycle. "
     "The arms are at maximum swing: the arm on the front-leg side is swung "
     "BACK, the other arm is swung FORWARD across the body."),
    ("DOWN",
     "All the body weight is on the front boot, which is flat on the ground "
     "under the hips; the back leg is bent at the knee and LIFTED off the "
     "ground behind, the boot visibly in the air. The hips are still low and "
     "the torso leans slightly forward."),
    ("PASSING",
     "The lifted leg has swung forward and is now passing DIRECTLY UNDER the "
     "hip, knee bent, boot at ankle height - it is the only foot in the air. "
     "The other boot is planted flat, straight down under the body. The hips "
     "are at their HIGHEST. Both arms hang near neutral, close to the body."),
    ("UP",
     "The swinging leg has reached forward and is about to become the front "
     "leg, knee still slightly bent, boot just above the ground in front. The "
     "planted boot is behind under the hip, heel starting to lift. The hips "
     "are high and the body is rising into the next contact."),
]

RUN_KEYS = [
    ("CONTACT",
     "The front boot strikes the ground hard under the body; the back leg is "
     "trailing far behind with the knee deeply bent and the boot high in the "
     "air. The hips are low. The arms drive hard: one forward, one far back."),
    ("DOWN",
     "The support leg is deeply bent absorbing the landing, hips at the "
     "lowest point; the other leg is folded up behind with the boot almost "
     "touching the back of the thigh."),
    ("PUSH",
     "The support leg is fully extended pushing off, the body rising and "
     "leaning forward; the free leg swings forward with the knee high in "
     "front of the body."),
    ("FLIGHT",
     "BOTH boots are OFF THE GROUND - this is the airborne frame. The legs "
     "are scissored: one knee forward, the other leg stretched back. The body "
     "is at its highest."),
    ("REACH",
     "The forward leg extends to reach for the next landing, boot out in "
     "front; the trailing leg folds up behind. Arms are opposite to the legs."),
    ("GATHER",
     "The legs gather under the body preparing to land, both knees bent, the "
     "body starting to descend."),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", required=True, choices=["walk", "run"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--steps", type=int, default=25)
    ap.add_argument("--view", default="front", choices=["front", "side", "back"])
    ap.add_argument("--ref", default=REF)
    a = ap.parse_args()

    keys = WALK_KEYS if a.kind == "walk" else RUN_KEYS
    n = len(keys)

    view = a.view
    if view == "side":
        view_line = ("seen from the SIDE, the character walking toward the LEFT "
                     "edge of the image - a pure side profile, we see one eye, "
                     "one ear, one shoulder; the near leg is the one that lifts")
    elif view == "back":
        view_line = ("seen from DIRECTLY BEHIND - the back of the head, the back "
                     "of the robe, no face visible at all")
    else:
        view_line = "seen from the FRONT (character facing the camera)"

    parts = []
    for i, (label, desc) in enumerate(keys, 1):
        parts.append("FRAME %d (%s): %s" % (i, label, desc))
    frame_text = "  ".join(parts)

    prompt = (
        BASE
        + "Show the SAME character %d times in ONE horizontal row, left to right, "
          "evenly spaced, identical scale and identical outfit. This is a %s CYCLE "
          "%s. " % (n, a.kind.upper(), view_line)
        + "These are consecutive keyframes of one cycle, NOT four separate poses. "
        + frame_text
        + "  Every frame must show clearly different leg positions. "
        + "The lower body is where the motion happens - do not repeat the same "
          "leg arrangement twice. "
        + "Keep facing the camera in every frame. Each figure complete head to "
          "boots, not overlapping its neighbours."
    )

    w, h = 1536, 768
    ref = Q.upload_image(a.ref) if a.ref and os.path.exists(a.ref) else None
    wf = Q.build(prompt, NEG, w, h, a.steps, a.seed, 1.0, ref, ref_resolution=1024)
    print("%s: %d keys, canvas %dx%d" % (a.kind, n, w, h), flush=True)
    imgs = Q.run(wf, out=a.out)
    print("IMAGES", imgs)


if __name__ == "__main__":
    main()
