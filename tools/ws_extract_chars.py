# -*- coding: utf-8 -*-
"""Extract a batch of character textures to PNG for visual inspection."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ws_tex import open_pak, extract  # noqa: E402

WANT = [
    "TongYong/Hero_WuDang/Textures/Hero_WuDang.uexp",
    "TongYong/Hero_WuDang/Textures/walk.uexp",
    "TongYong/Hero_WuDang/Textures/Mawalk.uexp",
    "TongYong/Hero_WuDang/Textures/Mastay1.uexp",
    "TongYong/Hero/DiaoYu/Textures/DY_DaiJi.uexp",
    "DongWu/Lang/Textures/Lang.uexp",
    "TongYong/ASan/Textures/move.uexp",
    "TongYong/ASan/Textures/att.uexp",
    "TongYong/Boy/Textures/run.uexp",
    "TongYong/Girl/Textures/run.uexp",
    "TongYong/Boy_5/Textures/stay.uexp",
    "GaiBang/LiYuanXing/Textures/Stay.uexp",
    "ERenGu/ShaQuanJia/Textures/STAY.uexp",
]

PREFIX = "Wandering_Sword/Content/JH/Characters/"


def main():
    r = open_pak()
    outdir = os.path.join("out_tex", "chars")
    os.makedirs(outdir, exist_ok=True)
    for rel in WANT:
        full = PREFIX + rel
        try:
            d = r.get(full)
        except Exception as e:
            print("MISS", rel, e)
            continue
        res = extract(d)
        if not res or "error" in res:
            print("FAIL", rel, res.get("error") if res else "no header")
            continue
        name = rel.split("/")[-1].replace(".uexp", "")
        owner = rel.split("/")[1]
        path = os.path.join(outdir, "%s__%s.png" % (owner, name))
        res["image"].save(path)
        print("%-46s %dx%d fmt=%s -> %s" % (rel, res["w"], res["h"], res["fmt"], path))


if __name__ == "__main__":
    main()
