# -*- coding: utf-8 -*-
"""Inventory the game data tables (DataTables) inside the pak."""
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import repak  # noqa: E402
from ws_tex import PAK  # noqa: E402


def main():
    r = repak.PakBuilder().reader(PAK)
    ents = r.entries()

    tables = [e for e in ents if "/Tables/" in e]
    print("Tables entries:", len(tables))
    d = collections.Counter(e.rsplit("/", 1)[0].replace("Wandering_Sword/Content/JH/", "") for e in tables)
    for k, v in d.most_common(40):
        print("  %-52s %d" % (k, v))

    print("\n--- samples ---")
    for e in tables[:60]:
        print("  ", e.replace("Wandering_Sword/Content/JH/", ""))

    # Also localization + text
    print("\n=== locres / locmeta ===")
    for e in ents:
        if e.endswith((".locres", ".locmeta")):
            print("  ", e)


if __name__ == "__main__":
    main()
