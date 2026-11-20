#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""打印面板图的分带 alpha 覆盖率，用于人工判断九宫格 margin。"""
import os
import numpy as np
from PIL import Image

D = "godot/assets/ui"

TARGETS = [
    "jh_dialog_panel", "jh_dialog_panel_w", "jh_dialog_choice",
    "jh_panel_quest", "jh_panel_main", "jh_panel_desc",
    "jh_panel_quest_title", "jh_panel_desc_title",
    "jh_panel_tip", "jh_panel_hud_quest", "jh_panel_title_bar",
    "jh_panel_row", "jh_battle_banner", "jh_battle_hint",
    "jh_battle_info", "jh_portrait_frame", "jh_battle_portrait",
    "jh_result_win", "jh_result_lose",
]

BANDS = 12


def report(name):
    p = os.path.join(D, name + ".png")
    if not os.path.exists(p):
        print(f"{name:24s} MISSING")
        return
    im = Image.open(p).convert("RGBA")
    a = np.asarray(im).astype(np.float32)
    al = a[:, :, 3] / 255.0
    h, w = al.shape

    # 横向分带：每带平均 alpha
    cw = max(1, w // BANDS)
    cols = [al[:, i * cw:(i + 1) * cw if i < BANDS - 1 else w].mean() for i in range(BANDS)]
    # 纵向分带
    ch = max(1, h // BANDS)
    rows = [al[i * ch:(i + 1) * ch if i < BANDS - 1 else h, :].mean() for i in range(BANDS)]

    print(f"\n{name}  {w}x{h}")
    print("  列带 alpha: " + " ".join(f"{v:.2f}" for v in cols))
    print("  行带 alpha: " + " ".join(f"{v:.2f}" for v in rows))


def main():
    for n in TARGETS:
        report(n)


if __name__ == "__main__":
    main()
