# -*- coding: utf-8 -*-
"""Extract the full art set needed for the HDQ remake.

Outputs (all under out_tex/):
    hd_portraits/   900x835 watercolour character portraits (208)
    portraits/      500x534 bust portraits (442), 173x173 icons, 145x145 small
    sheets/         character animation sprite sheets
    ui/             panels, icons, loading art, world map
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ws_tex import open_pak, extract, find_header  # noqa: E402


def safe(s):
    return s.rsplit("/", 1)[-1].replace(".uexp", "")


def save(res, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    res["image"].save(path, optimize=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--what", default="all",
                    choices=["portraits", "sheets", "ui", "all"])
    args = ap.parse_args()

    r = open_pak()
    ents = r.entries()
    root = os.path.join("out_tex")

    if args.what in ("portraits", "all"):
        print("== portraits ==")
        tgt = [e for e in ents if "/Characters/Image/" in e and e.endswith(".uexp")]
        n = 0
        for e in tgt:
            res = extract(r.get(e))
            if not res or "error" in res:
                continue
            cls = "%dx%d" % (res["w"], res["h"])
            save(res, os.path.join(root, "portraits", cls, safe(e) + ".png"))
            n += 1
        print("   saved", n)

    if args.what in ("sheets", "all"):
        print("== character sprite sheets ==")
        tgt = [e for e in ents
               if "/Characters/" in e and "/Textures/" in e and e.endswith(".uexp")]
        n = 0
        for i, e in enumerate(tgt):
            if i % 5000 == 0:
                print("   ... %d/%d" % (i, len(tgt)), flush=True)
            res = extract(r.get(e))
            if not res or "error" in res:
                continue
            w, h = res["w"], res["h"]
            if w * h > 6_000_000 or w < 32 or h < 32:
                continue
            owner = e.split("/Characters/", 1)[1].split("/")[0]
            grp = e.split("/Characters/", 1)[1].split("/")[1]
            save(res, os.path.join(root, "sheets", owner, grp, safe(e) + ".png"))
            n += 1
        print("   saved", n)

    if args.what in ("ui", "all"):
        print("== ui art ==")
        tgt = [e for e in ents if e.endswith(".uexp") and (
            "/JHNeoUI/UIAssets" in e or "/UI/Fight" in e or "/UI/TopName" in e
            or "/UI/Common" in e or "/UI/Loading" in e)]
        n = 0
        for e in tgt:
            res = extract(r.get(e))
            if not res or "error" in res:
                continue
            rel = e.split("/Content/", 1)[1].rsplit(".", 1)[0]
            save(res, os.path.join(root, "ui", rel + ".png"))
            n += 1
        print("   saved", n)


if __name__ == "__main__":
    main()
