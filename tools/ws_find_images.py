# -*- coding: utf-8 -*-
"""Locate extractable images in the pak: raw PNGs, HeadImage textures, sprite sheets."""
import collections
import re

import repak

PAK = r"E:\Steam\steamapps\common\Wandering Sword\Wandering_Sword\Content\Paks\Wandering_Sword-WindowsNoEditor.pak"


def main():
    b = repak.PakBuilder()
    r = b.reader(PAK)
    entries = r.entries()

    # 1) raw PNGs
    pngs = [e for e in entries if e.lower().endswith(".png")]
    print("=== raw PNG entries: %d ===" % len(pngs))
    for e in pngs[:40]:
        print("  ", e)

    dirs = collections.Counter(e.rsplit("/", 1)[0] for e in pngs)
    print("\n--- png dirs ---")
    for d, c in dirs.most_common(20):
        print("  %-70s %d" % (d, c))

    # 2) HeadImage textures
    head = [e for e in entries if "HeadImage" in e and e.endswith(".uasset")]
    print("\n=== HeadImage .uasset: %d ===" % len(head))
    for e in head[:15]:
        print("  ", e)

    # 3) SPR_ sprite textures (2D sprite-sheet style)
    spr = [e for e in entries if "/SPR_" in e and e.endswith(".uasset")]
    print("\n=== SPR_ .uasset: %d ===" % len(spr))
    for e in spr[:20]:
        print("  ", e)

    # 4) Character dir structure
    print("\n=== Characters/ subdirs ===")
    chars = [e for e in entries if "/Characters/" in e]
    sub = collections.Counter()
    for e in chars:
        parts = e.split("/Characters/", 1)[1].split("/")
        if len(parts) > 1:
            sub[parts[0]] += 1
    for d, c in sub.most_common(30):
        print("  %-30s %d" % (d, c))

    # 5) Image dir
    img = [e for e in entries if "/Characters/Image/" in e]
    print("\n=== Characters/Image entries: %d ===" % len(img))
    for e in img[:25]:
        print("  ", e)


if __name__ == "__main__":
    main()
