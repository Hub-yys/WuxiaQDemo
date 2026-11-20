# -*- coding: utf-8 -*-
"""Use repak to open the Wandering Sword pak and list entries."""
import sys

import repak

PAK = r"E:\Steam\steamapps\common\Wandering Sword\Wandering_Sword\Content\Paks\Wandering_Sword-WindowsNoEditor.pak"


def main():
    print("opening pak ...")
    pak = repak.PakReader(PAK)
    entries = pak.files()
    print("entries:", len(entries))
    print("\n--- first 40 ---")
    for i, e in enumerate(entries[:40]):
        print("  %2d  %s" % (i, e))

    # look for likely character art
    print("\n--- interesting names ---")
    for kw in ("Character", "Portrait", "Head", "Npc", "Actor"):
        hits = [e for e in entries if kw.lower() in e.lower()]
        print("  %-10s %d" % (kw, len(hits)))
        for h in hits[:6]:
            print("      ", h)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001
        print("ERROR:", type(exc).__name__, exc)
        sys.exit(1)
