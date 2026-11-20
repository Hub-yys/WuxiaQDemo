# -*- coding: utf-8 -*-
"""Comprehensive inventory: what art categories exist in the pak?"""
import collections
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import repak  # noqa: E402
from ws_tex import PAK  # noqa: E402


def main():
    r = repak.PakBuilder().reader(PAK)
    ents = r.entries()

    # 1) Characters/Image name-suffix patterns
    img = [e for e in ents if "/Characters/Image/" in e and e.endswith(".uasset")]
    print("=== Characters/Image total: %d ===" % len(img))
    suffix = collections.Counter()
    for e in img:
        n = e.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        m = re.search(r"(HeadImage\d*)$", n)
        suffix[m.group(1) if m else "OTHER"] += 1
    for k, v in suffix.most_common(20):
        print("  %-16s %d" % (k, v))
    print("  -- OTHER samples --")
    others = [e for e in img if not re.search(r"HeadImage\d*$", e.rsplit("/", 1)[-1].rsplit(".", 1)[0])]
    for e in others[:20]:
        print("    ", e)

    # 2) Non-character art: backgrounds, scenes, UI
    print("\n=== top-level JH subdirs ===")
    jh = [e for e in ents if "/Content/JH/" in e]
    sub = collections.Counter()
    for e in jh:
        rest = e.split("/Content/JH/", 1)[1]
        sub[rest.split("/")[0]] += 1
    for k, v in sub.most_common(40):
        print("  %-28s %d" % (k, v))

    # 3) Map files
    print("\n=== .umap count: %d ===" % len([e for e in ents if e.endswith(".umap")]))
    maps = [e for e in ents if e.endswith(".umap")]
    for e in maps[:15]:
        print("  ", e)

    # 4) Look for scene/background art dirs
    print("\n=== dirs containing 'Bg' / 'Background' / 'Scene' / 'Map' ===")
    seen = set()
    for e in jh:
        low = e.lower()
        if any(k in low for k in ("/bg", "background", "scene", "/map", "tile")):
            d = e.rsplit("/", 1)[0]
            if d not in seen:
                seen.add(d)
    dircnt = collections.Counter()
    for e in jh:
        low = e.lower()
        if any(k in low for k in ("/bg", "background", "scene", "/map", "tile")):
            dircnt[e.rsplit("/", 1)[0]] += 1
    for d, c in dircnt.most_common(30):
        print("  %-72s %d" % (d.replace("Wandering_Sword/Content/JH/", ""), c))


if __name__ == "__main__":
    main()
