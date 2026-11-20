# -*- coding: utf-8 -*-
"""Find HD character art / CG / full-body illustrations in the pak."""
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import repak  # noqa: E402
from ws_tex import PAK  # noqa: E402


def main():
    r = repak.PakBuilder().reader(PAK)
    ents = r.entries()

    print("=== non-Characters top level under JH/ ===")
    c = collections.Counter()
    for e in ents:
        if not e.startswith("Wandering_Sword/Content/JH/"):
            continue
        rest = e[len("Wandering_Sword/Content/JH/"):]
        parts = rest.split("/")
        if parts[0] == "Characters":
            continue
        c["/".join(parts[:2])] += 1
    for k, v in c.most_common(60):
        print("  %-56s %d" % (k, v))

    print("\n=== CG / Illustration / Story keywords ===")
    kw = ("CG", "Illustration", "Story", "Movie", "Chapter", "Cover", "Poster", "Photo")
    for e in ents:
        base = e.rsplit("/", 1)[-1]
        if any(k in base for k in kw) and e.endswith(".uexp"):
            print("  ", e)


if __name__ == "__main__":
    main()
