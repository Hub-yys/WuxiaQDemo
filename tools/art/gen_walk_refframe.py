# -*- coding: utf-8 -*-
"""Re-generate walk frames using FRAME 0 as the reference, so the outfit matches.

## The drift

Generating each pose from the four-view turnaround let the model re-interpret the
character every time: robe length ended at the knee in frames 0 and 2 but at the
ankle in frames 1 and 3. Height was normalised afterwards, but hem length is a
generative decision and cannot be fixed numerically.

## Fix

Use the **already-approved frame 0** as the image reference for frames 1-3.
The model then has a single concrete target ("this exact figure, different legs")
instead of four views to average.

Usage:
    python gen_walk_refframe.py --frame 1 --ref _ref_frame0.png --out w1b.png
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import comfy_qwen as Q          # noqa: E402

NEG = ("pixel art, 8-bit, 16-bit, limited palette, flat cel shading, hard black "
       "outline, cartoon, low resolution, blurry, watermark, text, signature, "
       "background scenery, floor shadow, two characters, "
       "different character, different outfit, different robe length, "
       "different hairstyle, full-length robe, ankle-length robe, "
       "front view, back view, legs merged into one shape")

BASE = ("High-quality 2D game character illustration, semi-realistic anime style, "
        "soft painterly rendering with smooth gradient shading. Individual hair "
        "strands with highlights, cloth folds with soft light and shadow. "
        "NO black outline. "
        "COPY the character from the reference image exactly: same face, same "
        "hairstyle and topknot, same white hanfu robe CUT TO THE SAME LENGTH "
        "(mid-calf, hem above the boots), same deep indigo scarf, same wide indigo "
        "sleeves, same silver-grey belt plate, same dark boots. The clothing "
        "silhouette must be identical to the reference - only the legs change. "
        "Three-quarter view from the front-right, walking toward the right edge, "
        "body turned about 30 degrees toward the viewer, both legs clearly visible "
        "and separated; the near leg is LIT, the far leg slightly DARKER. "
        "Pure flat magenta background (#FF00AA), nothing else in the frame. ")

POSES = {
    0: ("The FAR (right, darker) leg is LIFTED: bent at the knee with its boot "
        "clearly OFF THE GROUND, hanging in the air. The NEAR (left, brighter) boot "
        "is planted flat on the ground carrying all the weight."),
    1: ("Standing on BOTH legs: both boots flat on the ground, the FAR (right, "
        "darker) boot having just landed slightly ahead of the near boot. Short "
        "stride, both knees almost straight."),
    2: ("The NEAR (left, brighter) leg is LIFTED AND REACHING FORWARD: knee raised, "
        "its boot clearly OFF THE GROUND and stretched out in FRONT of the body. The "
        "FAR (right, darker) boot is planted flat on the ground carrying the weight."),
    3: ("Standing on BOTH legs: both boots flat on the ground, the NEAR (left, "
        "brighter) boot having just landed slightly ahead of the far boot. Short "
        "stride, both knees almost straight."),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frame", type=int, required=True, choices=[0, 1, 2, 3])
    ap.add_argument("--ref", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--steps", type=int, default=30)
    a = ap.parse_args()

    prompt = BASE + POSES[a.frame] + (
        " Full body, head to boots, complete and not cropped, centred.")
    seed = a.seed if a.seed is not None else 2000 + a.frame * 53

    ref = Q.upload_image(a.ref)
    wf = Q.build(prompt, NEG, 768, 1024, a.steps, seed, 1.0, ref,
                 ref_resolution=1024)
    print("frame %d  ref=%s  seed=%d" % (a.frame, os.path.basename(a.ref), seed),
          flush=True)
    imgs = Q.run(wf, out=a.out)
    print("IMAGES", imgs)


if __name__ == "__main__":
    main()
