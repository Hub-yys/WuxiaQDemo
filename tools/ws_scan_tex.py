# -*- coding: utf-8 -*-
"""Bulk-scan all character textures in the pak and report dimensions/formats."""
import collections
import os
import sys

import repak

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ws_tex import PAK, find_header, extract  # noqa: E402


def main():
    r = repak.PakBuilder().reader(PAK)
    entries = r.entries()

    # All .uexp under Characters/*/*/Textures/
    tex = [e for e in entries
           if "/Characters/" in e and "/Textures/" in e and e.endswith(".uexp")]
    print("total character texture uexp: %d" % len(tex))

    ok = 0
    fail = 0
    fmt_counter = collections.Counter()
    size_counter = collections.Counter()
    rows = []
    for i, e in enumerate(tex):
        if i % 400 == 0:
            print("  ... %d/%d" % (i, len(tex)), flush=True)
        try:
            d = r.get(e)
        except Exception:
            fail += 1
            continue
        h = find_header(d)
        if not h:
            fail += 1
            continue
        ok += 1
        fmt_counter[h["name"]] += 1
        size_counter[(h["x"], h["y"])] += 1
        rows.append((e, h["x"], h["y"], h["name"], len(d)))

    print("\n=== parsed ok=%d fail=%d ===" % (ok, fail))
    print("\n--- pixel formats ---")
    for k, v in fmt_counter.most_common():
        print("  %-24s %d" % (k, v))
    print("\n--- sizes (top 25) ---")
    for (w, hh), v in size_counter.most_common(25):
        print("  %-18s %d" % ("%dx%d" % (w, hh), v))

    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out_tex", "scan.txt")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        for e, w, hh, nm, ln in rows:
            f.write("%s\t%d\t%d\t%s\t%d\n" % (e, w, hh, nm, ln))
    print("\nwrote", out)


if __name__ == "__main__":
    main()
