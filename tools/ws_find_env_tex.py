# -*- coding: utf-8 -*-
"""Find environment / scene art: ground, house, tree, foliage, props."""
import collections
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ws_tex import open_pak, find_header  # noqa: E402

KEYS = ["ground", "floor", "grass", "dirt", "stone", "rock", "tile",
        "house", "wall", "roof", "wood", "tree", "leaf", "bamboo",
        "water", "cloth", "banner", "lantern", "fence"]


def main():
    r = open_pak()
    ents = r.entries()
    tex = [e for e in ents if e.endswith(".uexp") and "/MapEditor/" in e]
    print("MapEditor uexp:", len(tex))

    hits = collections.defaultdict(list)
    for i, e in enumerate(tex):
        if i % 5000 == 0:
            print("  ... %d/%d" % (i, len(tex)), flush=True)
        low = e.lower()
        for k in KEYS:
            if k in low:
                try:
                    d = r.get(e)
                except Exception:
                    break
                h = find_header(d)
                if h and h["x"] >= 64:
                    hits[k].append((h["x"], h["y"], e.split("/Content/")[-1]))
                break

    for k in KEYS:
        v = hits.get(k, [])
        if not v:
            continue
        v.sort(key=lambda t: -(t[0] * t[1]))
        print("\n=== %s (%d) ===" % (k, len(v)))
        for w, hh, name in v[:12]:
            print("  %5dx%-5d  %s" % (w, hh, name))


if __name__ == "__main__":
    main()
