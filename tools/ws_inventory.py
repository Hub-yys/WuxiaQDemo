# -*- coding: utf-8 -*-
"""Inventory the Wandering Sword pak: classify entries and surface art assets."""
import collections
import sys

import repak

PAK = r"E:\Steam\steamapps\common\Wandering Sword\Wandering_Sword\Content\Paks\Wandering_Sword-WindowsNoEditor.pak"


def main():
    b = repak.PakBuilder()
    r = b.reader(PAK)
    entries = r.entries()
    print("total entries:", len(entries))

    ext = collections.Counter()
    top = collections.Counter()
    for e in entries:
        base = e.rsplit("/", 1)[-1]
        if "." in base:
            ext[base.rsplit(".", 1)[-1].lower()] += 1
        else:
            ext["(none)"] += 1
        top[e.split("/")[0]] += 1

    print("\n--- extensions ---")
    for k, v in ext.most_common(25):
        print("  %-10s %d" % (k, v))

    print("\n--- top-level dirs ---")
    for k, v in top.most_common(20):
        print("  %-30s %d" % (k, v))

    # Game content (exclude Engine/)
    game = [e for e in entries if not e.startswith("Engine/")]
    print("\ngame entries:", len(game))

    # Texture-ish names
    print("\n--- texture candidates (T_*.uasset) ---")
    tex = [e for e in game if "/T_" in e and e.endswith(".uasset")]
    print("count:", len(tex))
    for e in tex[:20]:
        print("  ", e)

    # character related
    print("\n--- paths containing Character/Char/Portrait/Head ---")
    for kw in ("Character", "Portrait", "Face", "Head", "Npc", "Actor"):
        hits = [e for e in game if kw in e]
        print("  %-10s %d" % (kw, len(hits)))
        for h in hits[:5]:
            print("       ", h)


if __name__ == "__main__":
    main()
