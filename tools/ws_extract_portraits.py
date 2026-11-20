# -*- coding: utf-8 -*-
"""Extract high-res character portraits (HeadImage1 = 900x835)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ws_tex import open_pak, extract  # noqa: E402

NAMES = [
    "T_Asan_HeadImage1",
    "T_BaiWuChang_HeadImage1",
    "T_BaiWeiYi_1_HeadImage1",
]


def main():
    r = open_pak()
    outdir = os.path.join("out_tex", "portraits")
    os.makedirs(outdir, exist_ok=True)
    prefix = "Wandering_Sword/Content/JH/Characters/Image/"
    for n in NAMES:
        try:
            d = r.get(prefix + n + ".uexp")
        except Exception as e:
            print("MISS", n, e)
            continue
        res = extract(d)
        if not res or "error" in res:
            print("FAIL", n, res.get("error") if res else "no header")
            continue
        p = os.path.join(outdir, n + ".png")
        res["image"].save(p)
        print("%-32s %dx%d -> %s" % (n, res["w"], res["h"], p))


if __name__ == "__main__":
    main()
