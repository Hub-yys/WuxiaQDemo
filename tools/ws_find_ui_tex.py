# -*- coding: utf-8 -*-
"""Scan UI art + map previews + any 2D-painted art."""
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ws_tex import open_pak, find_header  # noqa: E402


def main():
    r = open_pak()
    ents = r.entries()

    # UI-family textures, plus map quest/UI images
    cand = [e for e in ents if e.endswith(".uexp") and (
        "/JHNeoUI" in e or "/UI/" in e or "/JHGameUI" in e or "/UMG/" in e
        or "/L10N/" in e)]
    print("UI candidate uexp:", len(cand))

    rows = []
    for i, e in enumerate(cand):
        if i % 2000 == 0:
            print("  ... %d/%d" % (i, len(cand)), flush=True)
        try:
            d = r.get(e)
        except Exception:
            continue
        h = find_header(d)
        if not h:
            continue
        rows.append((h["x"] * h["y"], h["x"], h["y"], e.split("/Content/")[-1]))

    rows.sort(reverse=True)
    print("\n=== UI art parsed: %d ===" % len(rows))
    for px, w, hh, n in rows[:50]:
        print("  %5dx%-5d  %s" % (w, hh, n))

    # distribution of directory prefixes
    print("\n--- dirs ---")
    c = collections.Counter("/".join(n.split("/")[:3]) for _, _, _, n in rows)
    for k, v in c.most_common(25):
        print("  %-46s %d" % (k, v))


if __name__ == "__main__":
    main()
