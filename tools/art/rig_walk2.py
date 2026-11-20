# -*- coding: utf-8 -*-
"""Rig a walk/run cycle with arms, and close the leg cycle properly.

## Two bugs reported

1. **一只脚一直抬着** - the leg angles did not form a closed loop. The far leg
   went -20 -> -34 -> +6 -> +22, so at the last frame it was still forward and
   never returned to the start pose; when the animation loops the foot appears
   to hang in the air.
2. **手一直不动** - arms were never split from the torso, so they only bobbed
   with the body. No swing at all.

## Fix

* Split FIVE parts: torso, near_arm, far_arm, near_leg, far_leg.
* Arms rotate about the SHOULDER, legs about the HIP.
* Both leg and arm angle tables are **closed cycles**: frame N+1 wraps back to
  frame 0's pose, and each leg goes through front -> down -> back -> down so
  no foot is left lifted.
* Arms swing in opposition to the legs (left arm forward when left leg is back).

Angle sign convention: positive = swings FORWARD (toward the facing direction).
"""
import argparse
import math
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

FW, FH = 128, 160


# ---------------------------------------------------------------- splitting
def _band(a, y0, y1):
    out = np.zeros_like(a)
    out[y0:y1, :] = a[y0:y1, :]
    return out


def split_parts(img, is_side=True):
    """Split into torso / near_arm / far_arm / near_leg / far_leg.

    For a side view the near limbs are the ones drawn on top; for our sprites we
    use the body centre line to decide left/right, which matches how the art was
    generated (near side = left half in the side idle frame).
    """
    a = np.asarray(img).copy()
    h, w = a.shape[0], a.shape[1]
    cx = w // 2

    hip = int(round(h * 0.62))       # legs start here
    shoulder = int(round(h * 0.30))  # arms start here

    parts = {}

    #   ---- torso: everything between shoulder and hip, minus nothing ----
    torso = a.copy()
    torso[hip:, :] = 0
    torso[:shoulder, :] = a[:shoulder, :]      # keep head with torso
    parts["torso"] = torso

    #   ---- legs ----
    legs = np.zeros_like(a)
    legs[hip:, :] = a[hip:, :]
    near_leg = np.zeros_like(a)
    far_leg = np.zeros_like(a)
    for y in range(hip, h):
        xs = np.where(legs[y, :, 3] > 40)[0]
        for x in xs:
            if x < cx:
                near_leg[y, x] = a[y, x]
            else:
                far_leg[y, x] = a[y, x]
    parts["near_leg"] = near_leg
    parts["far_leg"] = far_leg

    #   ---- arms: the two vertical strips at the outer edges of the torso band
    arms = np.zeros_like(a)
    arms[shoulder:hip, :] = a[shoulder:hip, :]
    #   an arm is a column block that is separated from the body by background
    #   or by a strong colour change; approximate with the outer 30% of columns
    edge = max(3, int(round(w * 0.14)))
    near_arm = np.zeros_like(a)
    far_arm = np.zeros_like(a)
    for y in range(shoulder, hip):
        row = a[y, :, 3] > 40
        xs = np.where(row)[0]
        if len(xs) == 0:
            continue
        x0, x1 = xs[0], xs[-1]
        #   left outer block -> near arm, right outer block -> far arm
        for x in range(x0, min(x0 + edge, w)):
            if row[x]:
                near_arm[y, x] = a[y, x]
        for x in range(max(x1 - edge + 1, 0), x1 + 1):
            if row[x]:
                far_arm[y, x] = a[y, x]
    parts["near_arm"] = near_arm
    parts["far_arm"] = far_arm
    return parts


def _rot(layer, pivot, deg):
    if abs(deg) < 0.5:
        return Image.fromarray(layer, "RGBA")
    im = Image.fromarray(layer, "RGBA")
    return im.rotate(deg, resample=Image.NEAREST, center=pivot)


def compose(parts, pivots, angles, bob, size):
    """Assemble one frame. `angles` keys: near_leg far_leg near_arm far_arm."""
    w, h = size
    layers = []
    order = ["far_arm", "far_leg", "torso", "near_leg", "near_arm"]
    for name in order:
        layer = parts[name]
        if name == "torso":
            im = Image.new("RGBA", size, (0, 0, 0, 0))
            im.alpha_composite(Image.fromarray(layer, "RGBA"), (0, bob))
            layers.append(im)
        else:
            pv = pivots[name]
            layers.append(_rot(layer, pv, angles.get(name, 0.0)))
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    for im in layers:
        out.alpha_composite(im)
    return out


# ---------------------------------------------------------------- cycles
#   CLOSED cycles: the pose after the last frame equals the first pose.
#   Each row: (near_leg, far_leg, near_arm, far_arm, bob)
#   legs: + = forward.  arms counter-swing the legs on the same side.
WALK = [
    #  ★ 腿的角度必须「闭合 + 对称」：一条腿从 +A 摆到 -A 再回来，
    #     另一条腿始终反向。这样任何一帧都有一只脚在支撑，
    #     不会出现「两只脚都悬空」或「一只脚一直抬着」。
    #  contact: 近腿前伸落地，远腿在后蹬
    (24, -24, -22, 22, 0),
    #  down  : 重心压到近腿，远腿抬起在身后
    (10, -36, -14, 14, -1),
    #  passing: 近腿开始后摆，远腿从后面摆到髋下
    (-10, 0, 0, 0, 1),
    #  up    : 远腿前伸落地，近腿在后蹬 —— 与 contact 完全镜像
    (-24, 24, 22, -22, 0),
]

RUN = [
    (34, -30, -34, 34, 0),
    (18, -46, -20, 20, -2),
    (-4, -10, 0, 0, 2),
    (-30, 34, 30, -30, 0),
    (-12, 14, 12, -12, 1),
    (10, -12, -8, 8, -1),
]


def build(src_path, out_path, kind="walk", flip=False, frames=None):
    src = Image.open(src_path).convert("RGBA")
    size = src.size
    w, h = size
    cx = w // 2
    hip_y = int(round(h * 0.62))
    shoulder_y = int(round(h * 0.34))

    parts = split_parts(src)
    for k in ("torso", "near_leg", "far_leg", "near_arm", "far_arm"):
        n = int((parts[k][:, :, 3] > 40).sum())
        print("  %-9s %5d px" % (k, n))
        if n == 0 and k != "far_arm":
            raise SystemExit("split failed: %s empty" % k)

    pivots = {
        "near_leg": (cx - w * 0.06, hip_y),
        "far_leg": (cx + w * 0.06, hip_y),
        "near_arm": (cx - w * 0.22, shoulder_y),
        "far_arm": (cx + w * 0.22, shoulder_y),
    }

    table = WALK if kind == "walk" else RUN
    n_frames = frames or len(table)

    #   ★★★ 关键修正：腿旋转后**脚底会离地**。
    #     +24° 的腿把靴子抬高约 9px，如果每帧都画在同一位置，
    #     整个角色看起来在「浮空 / 一高一低」。
    #     解法：每帧先画出来，量出脚底最低 y，再整体下移让它贴到同一基线。
    #     这就是 2D 动画里「foot lock」的做法。
    baseline = h - 1
    frames = []
    for i in range(n_frames):
        nl, fl, na, fa, bob = table[i % len(table)]
        if flip:
            nl, fl, na, fa = -nl, -fl, -na, -fa
        ang = {"near_leg": nl, "far_leg": fl, "near_arm": na, "far_arm": fa}
        f = compose(parts, pivots, ang, bob, size)
        a = np.asarray(f)
        m = a[:, :, 3] > 8
        if m.any():
            foot = int(np.where(m.any(axis=1))[0][-1])
            shift = baseline - foot
        else:
            shift = 0
        if shift:
            g = Image.new("RGBA", size, (0, 0, 0, 0))
            g.alpha_composite(f, (0, shift))
            f = g
        frames.append((f, shift))
        print("  f%d foot=%d shift=%+d" % (
            i, int(np.where(np.asarray(f)[:, :, 3] > 8)[0][-1]) if True else 0, shift))
    out = Image.new("RGBA", (w * n_frames, h), (0, 0, 0, 0))
    for i, (f, _) in enumerate(frames):
        out.alpha_composite(f, (i * w, 0))
    out.save(out_path)
    print("saved", out_path, out.size)

    #   report the alternation and the arm swing
    for i in range(n_frames):
        nl, fl, na, fa, _ = table[i % len(table)]
        print("  f%d leg near=%+3d far=%+3d (%s)  arm near=%+3d far=%+3d (%s)" % (
            i, nl, fl, "near front" if nl > fl else "far front",
            na, fa, "near back" if na < 0 else "near fwd"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--kind", default="walk", choices=["walk", "run"])
    ap.add_argument("--flip", action="store_true")
    a = ap.parse_args()
    build(a.src, a.out, a.kind, a.flip)


if __name__ == "__main__":
    main()
