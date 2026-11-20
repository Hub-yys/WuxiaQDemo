# -*- coding: utf-8 -*-
"""Extract samples of the largest character textures + duel scenes to judge resolution."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ws_tex import open_pak, extract  # noqa: E402

SAMPLES = [
    "DongWu/DuShe_10/Textures/ds.uexp",
    "ERenGu/BaiWuChang/Textures/BaiWuChang.uexp",
    "DongWu/JuMang/Textures/jm.uexp",
    "TongYong/Hero_WuDang/Textures/duijian.uexp",
    "TongYong/Hero_WuDang/Textures/duiquan.uexp",
    "DongWu/Xiong/Textures/Xiong.uexp",
    "ERenGu/YeChenChen/Textures/YeChenChen.uexp",
    "TongYong/Hero_MengZhu/Textures/caojian.uexp",
    "ChangShengDian/GaoFuJi/Textures/GFJ.uexp",
    "ERenGu/QianShouGuai/Textures/QianShouGuai.uexp",
]

PREFIX = "Wandering_Sword/Content/JH/Characters/"


def main():
    r = open_pak()
    outdir = os.path.join("out_tex", "big")
    os.makedirs(outdir, exist_ok=True)
    for rel in SAMPLES:
        try:
            d = r.get(PREFIX + rel)
        except Exception as e:
            print("MISS", rel, e)
            continue
        res = extract(d)
        if not res or "error" in res:
            print("FAIL", rel, res.get("error") if res else "no header")
            continue
        owner = rel.split("/")[1]
        name = rel.split("/")[-1].replace(".uexp", "")
        p = os.path.join(outdir, "%s__%s.png" % (owner, name))
        res["image"].save(p)
        print("%-52s %5dx%-5d -> %s" % (rel, res["w"], res["h"], p))


if __name__ == "__main__":
    main()
