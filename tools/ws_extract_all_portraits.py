# -*- coding: utf-8 -*-
"""Bulk extract every HeadImage portrait, grouped by size class."""
import os
import sys
import multiprocessing as mp

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def work(chunk):
    from ws_tex import open_pak, extract
    r = open_pak()
    out = []
    for e in chunk:
        try:
            d = r.get(e)
        except Exception:
            continue
        res = extract(d)
        if not res or "error" in res:
            continue
        out.append((e, res["w"], res["h"], res["image"]))
    return out


def main():
    from ws_tex import open_pak
    r = open_pak()
    ents = r.entries()
    targets = [e for e in ents
               if "/Characters/Image/" in e and e.endswith(".uexp")]
    print("targets:", len(targets))

    outdir = os.path.join("out_tex", "all_portraits")
    os.makedirs(outdir, exist_ok=True)

    n = 0
    skipped = 0
    for i, e in enumerate(targets):
        if i % 200 == 0:
            print("  ... %d/%d" % (i, len(targets)), flush=True)
        try:
            d = r.get(e)
        except Exception:
            skipped += 1
            continue
        from ws_tex import extract
        res = extract(d)
        if not res or "error" in res:
            skipped += 1
            continue
        name = e.rsplit("/", 1)[-1].replace(".uexp", "")
        w, h = res["w"], res["h"]
        sub = "%dx%d" % (w, h)
        os.makedirs(os.path.join(outdir, sub), exist_ok=True)
        res["image"].save(os.path.join(outdir, sub, name + ".png"))
        n += 1

    print("\nsaved %d, skipped %d" % (n, skipped))


if __name__ == "__main__":
    main()
