# -*- coding: utf-8 -*-
"""List the largest character textures (potential HD sprites) and extract samples."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ws_tex import open_pak, extract  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out_tex", "hd_probe")
os.makedirs(OUT, exist_ok=True)


def main():
    r = open_pak()
    ents = r.entries()
    cands = []
    for e in ents:
        if not e.startswith("Wandering_Sword/Content/JH/Characters/"):
            continue
        if not e.endswith(".uexp"):
            continue
        if "/Textures/" not in e:
            continue
        sub = e[len("Wandering_Sword/Content/JH/Characters/"):]
        # skip Image/ (portraits already done)
        if sub.startswith("Image/"):
            continue
        cands.append(e)

    print("candidate uexp:", len(cands))
    rows = []
    for e in cands:
        try:
            d = r.get(e)
        except Exception:
            continue
        got = extract(d)
        if not got or "image" not in got:
            continue
        im = got["image"]
        w, h, fmt = got["w"], got["h"], got["fmt"]
        rows.append((w * h, w, h, fmt, e, im))

    rows.sort(reverse=True, key=lambda t: t[0])
    print("\nTop 40 largest character textures:")
    for area, w, h, fmt, e, im in rows[:40]:
        print("  %-9s %5dx%-5d %-16s %s" % (area, w, h, fmt, e.replace("Wandering_Sword/Content/JH/Characters/", "")))

    print("\nSize histogram (w>200 and h>200):")
    hist = {}
    for area, w, h, fmt, e, im in rows:
        if w > 200 and h > 200:
            hist[(w, h)] = hist.get((w, h), 0) + 1
    for (w, h), n in sorted(hist.items(), key=lambda kv: -kv[1])[:25]:
        print("   %5dx%-5d  %d" % (w, h, n))

    os.makedirs(OUT, exist_ok=True)
    for i, (area, w, h, fmt, e, im) in enumerate(rows[:12]):
        name = e.rsplit("/", 1)[-1].replace(".uexp", "") + "_%dx%d" % (w, h)
        im.save(os.path.join(OUT, "%02d_%s.png" % (i, name)))
    print("\nsaved 12 samples to", os.path.normpath(OUT))


if __name__ == "__main__":
    main()
