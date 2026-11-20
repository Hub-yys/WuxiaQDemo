# -*- coding: utf-8 -*-
"""Run one Qwen-Image generation through a running ComfyUI server.

This is the minimal end-to-end check: GGUF denoiser + GGUF text encoder + VAE
all on a 12 GB card. If this works, the sprite pipeline can call it.

Usage:
    python comfy_generate.py --prompt "..." [--out file.png]
"""
import argparse
import json
import time
import urllib.request
import uuid

SERVER = "http://127.0.0.1:8188"


def build_workflow(prompt, neg="", w=1024, h=1024, steps=8, seed=1,
                   unet="qwen_image_2.1_Q4_K_M.gguf",
                   clip="Qwen2.5-VL-7B-Instruct-Q4_K_M.gguf",
                   vae="qwen_image_vae.safetensors"):
    """Qwen-Image graph. Node ids are arbitrary but must be consistent."""
    return {
        "1": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": unet}},
        "2": {"class_type": "CLIPLoaderGGUF",
              "inputs": {"clip_name": clip, "type": "qwen_image"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": vae}},
        "4": {"class_type": "CLIPTextEncode",
              "inputs": {"clip": ["2", 0], "text": prompt}},
        "5": {"class_type": "CLIPTextEncode",
              "inputs": {"clip": ["2", 0], "text": neg}},
        "6": {"class_type": "EmptySD3LatentImage",
              "inputs": {"width": w, "height": h, "batch_size": 1}},
        "7": {"class_type": "KSampler",
              "inputs": {"model": ["1", 0], "positive": ["4", 0],
                         "negative": ["5", 0], "latent_image": ["6", 0],
                         "seed": seed, "steps": steps, "cfg": 2.5,
                         "sampler_name": "euler", "scheduler": "simple",
                         "denoise": 1.0}},
        "8": {"class_type": "VAEDecode",
              "inputs": {"samples": ["7", 0], "vae": ["3", 0]}},
        "9": {"class_type": "SaveImage",
              "inputs": {"images": ["8", 0], "filename_prefix": "qw"}},
    }


def queue(wf):
    cid = str(uuid.uuid4())
    body = json.dumps({"prompt": wf, "client_id": cid}).encode()
    req = urllib.request.Request(f"{SERVER}/prompt", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())["prompt_id"]


def wait(prompt_id, timeout=600):
    t0 = time.time()
    while time.time() - t0 < timeout:
        with urllib.request.urlopen(f"{SERVER}/history/{prompt_id}", timeout=30) as r:
            h = json.loads(r.read())
        if prompt_id in h:
            out = h[prompt_id]
            if out.get("outputs"):
                return out
            if out.get("status", {}).get("status_str") == "error":
                raise RuntimeError(json.dumps(out.get("status"))[:800])
        time.sleep(2)
    raise TimeoutError("generation did not finish in %ss" % timeout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--neg", default="blurry, low quality, watermark, text")
    ap.add_argument("--w", type=int, default=1024)
    ap.add_argument("--h", type=int, default=1024)
    ap.add_argument("--steps", type=int, default=8)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    wf = build_workflow(a.prompt, a.neg, a.w, a.h, a.steps, a.seed)
    t0 = time.time()
    pid = queue(wf)
    print("queued", pid, flush=True)
    out = wait(pid)
    print("done in %.1fs" % (time.time() - t0))
    imgs = []
    for node in out["outputs"].values():
        imgs += node.get("images", [])
    for im in imgs:
        print("image:", im["filename"], im.get("subfolder", ""))
    if a.out and imgs:
        im = imgs[0]
        q = urllib.request.urlencode({
            "filename": im["filename"],
            "subfolder": im.get("subfolder", ""),
            "type": im.get("type", "output"),
        }) if False else None
        url = (f"{SERVER}/view?filename={urllib.parse.quote(im['filename'])}"
               f"&subfolder={urllib.parse.quote(im.get('subfolder',''))}"
               f"&type={im.get('type','output')}")
        with urllib.request.urlopen(url, timeout=60) as r:
            data = r.read()
        open(a.out, "wb").write(data)
        print("saved", a.out, len(data), "bytes")


if __name__ == "__main__":
    import urllib.parse  # noqa: F401  (used in main)
    main()
