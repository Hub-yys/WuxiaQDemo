# -*- coding: utf-8 -*-
"""Probe UE DataTable (.uexp) structure: rows + property names."""
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import repak  # noqa: E402
from ws_tex import PAK  # noqa: E402


def ascii_runs(d, minlen=3):
    return [(m.start(), m.group().decode("latin-1"))
            for m in re.finditer(rb"[ -~]{%d,}" % minlen, d)]


def main():
    r = repak.PakBuilder().reader(PAK)
    base = "Wandering_Sword/Content/JH/Tables/"
    for name in ["items", "skills", "Guilds", "Maps"]:
        for ext in (".uasset", ".uexp"):
            path = base + name + ext
            try:
                d = r.get(path)
            except Exception as e:
                print("MISS", path, e)
                continue
            print("\n=== %-14s %8d bytes ===" % (name + ext, len(d)))
            runs = ascii_runs(d)
            print("   ascii runs:", len(runs))
            for off, s in runs[:50]:
                print("     @%-9d %r" % (off, s[:70]))


if __name__ == "__main__":
    main()
