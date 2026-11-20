# -*- coding: utf-8 -*-
"""Find the largest textures across the WHOLE pak (scenes, backgrounds, HD sprites)."""
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ws_tex import open_pak, find_header  # noqa: E402


def main():
    r = open_pak()
    ents = r.entries()
    tex = [e for e in ents if e.endswith(".uexp")]
    print("total uexp:", len(tex))

    big = []
    dirs = collections.Counter()
    for i, e in enumerate(tex):
        if i % 20000 == 0:
            print("  ... %d/%d" % (i, len(tex)), flush=True)
        try:
            d = r.get(e)
        except Exception:
            continue
        h = find_header(d)
        if not h:
            continue
        px = h["x"] * h["y"]
        if px >= 1_500_000:  # >= ~1.5MP
            big.append((px, h["x"], h["y"], e))
            top = e.split("/Content/", 1)[-1].split("/")[0] if "/Content/" in e else e.split("/")[0]
            dirs[top] += 1

    big.sort(reverse=True)
    print("\n=== textures >= 1.5MP: %d ===" % len(big))
    for px, w, hh, e in big[:60]:
        print("  %5dx%-5d (%5.1fMP)  %s" % (w, hh, px / 1e6, e.split("/Content/")[-1]))
    print("\n--- by top dir ---")
    for k, v in dirs.most_common(20):
        print("  %-28s %d" % (k, v))


if __name__ == "__main__":
    main()
