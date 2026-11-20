# -*- coding: utf-8 -*-
"""Turn a still side-view figure into a walking video with MiniMax H3.

## Why video instead of generated frame sets

Seven attempts at asking the image model for a walk cycle all failed the same
way: the lifted leg never alternated, because in a profile view both legs look
identical and the model has no way to tell them apart. Video models do not have
that problem - they are trained on motion, so "walk" is one continuous action and
the legs must alternate physically.

## How H3 is driven

`MiniMaxH3ImageToVideo` takes an optional `first_frame` (and `last_frame`).
Feeding the approved standing figure as `first_frame` pins the character - the
outfit, face and colours come from the image, not from the prompt, which removes
the drift that made every generated frame look like a different person.

    first_frame  side view, standing            <- from the turnaround
    prompt       "he walks to the right ..."
    length       124 frames  (~5s at 24fps)

## Output

`output/video/*.mp4` - then frames are extracted and sliced into a sprite strip.

Usage:
    python gen_walk_video.py --first side.png --out walk.mp4
"""
import argparse
import json
import os
import shutil
import sys
import urllib.request

BASE = r"E:\MiniMax H3"
PORTABLE = os.path.join(BASE, "ComfyUI_windows_portable")
COMFY = os.path.join(PORTABLE, "ComfyUI")
INPUT_DIR = os.path.join(COMFY, "input")
GRAPH = os.path.join(BASE, "workflows", "h3_t2v_api.json")
SERVER = "http://127.0.0.1:8188"


def upload_image(path):
    """Copy the image into ComfyUI/input and return the name H3 can load."""
    os.makedirs(INPUT_DIR, exist_ok=True)
    name = os.path.basename(path)
    dst = os.path.join(INPUT_DIR, name)
    if os.path.abspath(path) != os.path.abspath(dst):
        shutil.copyfile(path, dst)
    return name


def build_graph(prompt, first_name, width, height, length, seed, prefix):
    with open(GRAPH, encoding="utf-8") as f:
        g = json.load(f)

    #   node 6 = MiniMaxH3ImageToVideo
    g["6"]["inputs"]["prompt"] = prompt
    g["6"]["inputs"]["width"] = width
    g["6"]["inputs"]["height"] = height
    g["6"]["inputs"]["length"] = length
    g["10"]["inputs"]["noise_seed"] = seed
    g["15"]["inputs"]["filename_prefix"] = prefix

    #   first_frame needs an IMAGE. Add a LoadImage node and wire it in.
    if first_name:
        g["20"] = {"class_type": "LoadImage",
                   "inputs": {"image": first_name, "upload": "image"}}
        g["6"]["inputs"]["first_frame"] = ["20", 0]
    return g


def submit(graph):
    body = json.dumps({"prompt": graph, "client_id": "walk"}).encode()
    req = urllib.request.Request(SERVER + "/prompt", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())["prompt_id"]


def wait(pid, timeout=3600):
    import time
    t0 = time.time()
    while time.time() - t0 < timeout:
        with urllib.request.urlopen(f"{SERVER}/history/{pid}", timeout=60) as r:
            h = json.loads(r.read())
        if pid in h:
            st = h[pid]
            for m in st.get("status", {}).get("messages", []) or []:
                if m[0] == "execution_error":
                    raise RuntimeError(json.dumps(m[1], ensure_ascii=False)[:600])
            files = []
            for node in (st.get("outputs") or {}).values():
                for key in ("images", "gifs", "videos"):
                    for it in node.get(key, []) or []:
                        files.append(os.path.join(COMFY, "output",
                                                  it.get("subfolder", ""),
                                                  it.get("filename", "")))
            if files:
                print("done in %.0fs" % (time.time() - t0))
                return files
        time.sleep(3)
    raise TimeoutError("no output")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--first", required=True, help="still image used as first frame")
    ap.add_argument("--out", default="")
    ap.add_argument("--prompt", default=None)
    ap.add_argument("--width", type=int, default=832)
    ap.add_argument("--height", type=int, default=480)
    ap.add_argument("--length", type=int, default=124)
    ap.add_argument("--seed", type=int, default=7777)
    ap.add_argument("--prefix", default="video/walk")
    a = ap.parse_args()

    prompt = a.prompt or (
        "The character in the reference image walks to the RIGHT across the frame. "
        "A clean side view, camera locked off and static, no camera movement. "
        "Full walk cycle: he steps forward with one leg, plants it, then swings the "
        "other leg forward past it, and repeats, so the two legs clearly alternate "
        "with every step. Arms swing naturally in opposition to the legs, the long "
        "robe and hair sway with the motion. Both feet visibly leave and touch the "
        "ground in turn. The background stays the same flat colour throughout. "
        "Smooth, even, natural walking pace. No talking, no gestures.")

    name = upload_image(a.first)
    print("first_frame:", name)
    g = build_graph(prompt, name, a.width, a.height, a.length, a.seed, a.prefix)
    pid = submit(g)
    print("queued", pid, flush=True)
    files = wait(pid)
    print("FILES", files)
    if a.out and files:
        shutil.copyfile(files[0], a.out)
        print("copied ->", a.out)


if __name__ == "__main__":
    main()
