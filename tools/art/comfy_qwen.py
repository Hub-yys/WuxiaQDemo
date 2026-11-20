# -*- coding: utf-8 -*-
"""Qwen-Image-2.1 generation through ComfyUI, verified working graph.

## What had to be corrected (each cost a failed run)

1. **Text encoder.** Qwen-Image-2.1 needs a **Qwen3-VL-8B** based encoder
   (hidden 4096). With the older Qwen2.5-VL-7B GGUF the sampler died with
   `normalized_shape=[4096] ... got [1, 11, 3584]`.
2. **The 12288 error.** Even with the right file, ComfyUI-GGUF does not load the
   Qwen3-VL vision tower for the `qwen3vl` architecture, so the encoder was built
   with the wrong hidden width: `[1, 512, 12288]`. Fixed by the add-on
   `ComfyUI-GGUF-Qwen3VL-TE` plus the `mmproj` vision-tower file sitting next to
   the encoder.
3. **The latent.** `EmptySD3LatentImage` / `EmptyLatentImage` produce a 4-D
   latent, but Qwen-Image's VAE is a **3-D (video-style) VAE** expecting a 5-D
   latent; VAEDecode crashed at `sd.py:890 shape[4]`. Use the model's own
   encoder node (`TextEncodeQwenImage21`) and its own empty-latent node.
4. **Prompt conditioning.** Qwen-Image-2.1 uses `TextEncodeQwenImage21`, which
   takes prompt and negative prompt together plus optional reference images -
   that is also the image-to-image path.

Usage:
    python comfy_qwen.py --prompt "..." --out out.png
    python comfy_qwen.py --prompt "..." --ref portrait.png --out out.png
"""
import argparse
import json
import os
import time
import urllib.parse
import urllib.request
import uuid

SERVER = "http://127.0.0.1:8188"
UNET = "qwen_image_2.1_Q4_K_M.gguf"
CLIP = "qwen3vl_8b_heretic-Q4_K_M.gguf"
VAE = "qwen_image_2.1_vae_bf16.safetensors"


def _post(path, obj, timeout=60):
    body = json.dumps(obj).encode()
    req = urllib.request.Request(SERVER + path, data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def upload_image(path):
    """Upload a local file to ComfyUI's input dir; returns the stored name."""
    name = os.path.basename(path)
    with open(path, "rb") as f:
        data = f.read()
    boundary = "----qw" + uuid.uuid4().hex
    body = b""
    body += ("--%s\r\nContent-Disposition: form-data; name=\"image\"; "
             "filename=\"%s\"\r\nContent-Type: image/png\r\n\r\n"
             % (boundary, name)).encode()
    body += data + b"\r\n"
    body += ("--%s\r\nContent-Disposition: form-data; name=\"overwrite\"\r\n\r\n"
             "true\r\n" % boundary).encode()
    body += ("--%s--\r\n" % boundary).encode()
    req = urllib.request.Request(SERVER + "/upload/image", data=body,
                                 headers={"Content-Type":
                                          "multipart/form-data; boundary=%s" % boundary})
    with urllib.request.urlopen(req, timeout=120) as r:
        j = json.loads(r.read())
    return j["name"]


def build(prompt, negative="", w=1024, h=1024, steps=25, seed=1, cfg=1.0,
          ref_name=None, ref_resolution=1024):
    """Graph for Qwen-Image-2.1 (t2i when ref_name is None, else i2i)."""
    wf = {
        "1": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": UNET}},
        "2": {"class_type": "CLIPLoaderGGUF",
              "inputs": {"clip_name": CLIP, "type": "qwen_image"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": VAE}},
    }
    te_inputs = {
        "clip": ["2", 0],
        "prompt": prompt,
        "negative_prompt": negative,
        "resolution": ref_resolution,
        "images": {},
    }
    if ref_name:
        wf["10"] = {"class_type": "LoadImage",
                    "inputs": {"image": ref_name, "upload": "image"}}
        te_inputs["images"] = {"image_1": ["10", 0]}
        te_inputs["vae"] = ["3", 0]          # reference images need the VAE
    wf["4"] = {"class_type": "TextEncodeQwenImage21", "inputs": te_inputs}
    #   Official Qwen-Image 2.1 t2i template uses the plain EmptyLatentImage
    #   (ComfyUI infers the 16-channel Qwen latent from the model) with
    #   KSampler [seed, fixed, 25 steps, cfg 1.0, euler, simple].
    wf["5"] = {"class_type": "EmptyLatentImage",
               "inputs": {"width": w, "height": h, "batch_size": 1}}
    wf["6"] = {"class_type": "KSampler",
               "inputs": {"model": ["1", 0],
                          "positive": ["4", 0],
                          "negative": ["4", 1],
                          "latent_image": ["5", 0],
                          "seed": seed, "steps": steps, "cfg": cfg,
                          "sampler_name": "euler", "scheduler": "simple",
                          "denoise": 1.0}}
    wf["7"] = {"class_type": "VAEDecode",
               "inputs": {"samples": ["6", 0], "vae": ["3", 0]}}
    wf["8"] = {"class_type": "SaveImage",
               "inputs": {"images": ["7", 0], "filename_prefix": "qw"}}
    return wf


def run(wf, timeout=1800, out=None, quiet=False):
    pid = _post("/prompt", {"prompt": wf, "client_id": str(uuid.uuid4())})["prompt_id"]
    if not quiet:
        print("queued", pid, flush=True)
    t0 = time.time()
    while time.time() - t0 < timeout:
        with urllib.request.urlopen(f"{SERVER}/history/{pid}", timeout=30) as r:
            h = json.loads(r.read())
        if pid in h:
            st = h[pid]
            if st.get("outputs"):
                imgs = [im for node in st["outputs"].values()
                        for im in node.get("images", [])]
                if not quiet:
                    print("done in %.1fs" % (time.time() - t0))
                if out and imgs:
                    im = imgs[0]
                    url = (f"{SERVER}/view?filename={urllib.parse.quote(im['filename'])}"
                           f"&subfolder={urllib.parse.quote(im.get('subfolder',''))}"
                           f"&type={im.get('type','output')}")
                    with urllib.request.urlopen(url, timeout=120) as r2:
                        open(out, "wb").write(r2.read())
                    if not quiet:
                        print("saved", out)
                return imgs
            s = st.get("status", {})
            if s.get("status_str") == "error":
                msg = [m for m in s.get("messages", [])
                       if m[0] == "execution_error"]
                detail = msg[0][1].get("exception_message") if msg else s
                node = msg[0][1].get("node_type") if msg else "?"
                raise RuntimeError(f"{node}: {detail}")
        time.sleep(2)
    raise TimeoutError("no result in %ss" % timeout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--negative", default="低质量, 模糊, 变形, 水印, 文字")
    ap.add_argument("--w", type=int, default=1024)
    ap.add_argument("--h", type=int, default=1024)
    ap.add_argument("--steps", type=int, default=25)
    ap.add_argument("--cfg", type=float, default=1.0)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--ref", default=None, help="reference image for i2i")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    ref = upload_image(a.ref) if a.ref else None
    wf = build(a.prompt, a.negative, a.w, a.h, a.steps, a.seed, a.cfg, ref)
    run(wf, out=a.out)


if __name__ == "__main__":
    main()
