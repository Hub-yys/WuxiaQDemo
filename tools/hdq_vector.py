# -*- coding: utf-8 -*-
"""像素精灵 -> HDQ 矢量感重绘（纯 Pillow + numpy，不用 AI）。

核心算法（不是简单放大）：
  1. 只用「不透明像素」做调色板（上一版把透明区的黑色也量化进去，导致整张图变剪影）
  2. 逐色建二值掩膜 -> BICUBIC 上采样 SS 倍 -> 阈值 0.5 = 边界圆润的矢量块
  3. 按面积降序绘制（衣服/头发先，五官/装饰后）
  4. 每层：右上光源打光 + 内缘自我阴影（不描黑边，符合 HD-2D 需求）
  5. 整体外轮廓用 alpha 膨胀后的柔光描边
  6. LANCZOS 降采样到目标尺寸
"""
import numpy as np
from PIL import Image, ImageFilter

SS = 8
MIN_AREA = 12          # 源像素数小于此的色层并入最近主色
SHADE = 0.70
LIGHT_X, LIGHT_Y = 0.72, 0.35   # 光源方向（右上）


def _palette_merge(rgb, alpha_mask, min_area=MIN_AREA):
    """返回 [(count, (r,g,b), mask_bool)]，小色块并到最近的大色块。"""
    flat = rgb.reshape(-1, 3).astype(np.int32)
    amask = alpha_mask.reshape(-1)
    sel = flat[amask]
    if sel.size == 0:
        return []
    colors, counts = np.unique(sel, axis=0, return_counts=True)
    order = np.argsort(-counts)
    colors, counts = colors[order], counts[order]
    big = [(int(c), tuple(int(v) for v in col)) for col, c in zip(colors, counts) if c >= min_area]
    if not big:
        big = [(int(counts[0]), tuple(int(v) for v in colors[0]))]
    remap = {}
    for col, c in zip(colors, counts):
        if c >= min_area:
            continue
        d = ((np.array(big, dtype=np.int32)[:, :] if False else np.array([b[1] for b in big], dtype=np.int32)) - col) ** 2
        remap[tuple(int(v) for v in col)] = tuple(int(v) for v in [b[1] for b in big][int(d.sum(axis=1).argmin())])
    # 建层
    h, w = rgb.shape[:2]
    layers = []
    idxmap = np.zeros((h, w), dtype=np.int32) - 1
    groups = {}
    for gi, (cnt, col) in enumerate(big):
        groups[gi] = [np.zeros((h, w), bool), col, 0]
    lookup = {b[1]: b[0] for b in big}
    for y in range(h):
        for x in range(w):
            if not alpha_mask[y, x]:
                continue
            c = tuple(int(v) for v in rgb[y, x])
            if c in lookup:
                gi = [i for i, b in enumerate(big) if b[1] == c][0]
            else:
                gi = [i for i, b in enumerate(big) if b[1] == remap[c]][0]
            groups[gi][0][y, x] = True
            groups[gi][2] += 1
    for gi in sorted(groups, key=lambda g: -groups[g][2]):
        m, col, cnt = groups[gi]
        if cnt == 0:
            continue
        layers.append((cnt, col, m))
    return layers


def _smooth_mask(mask, ss=SS, bias=0.42):
    """二值掩膜 -> 平滑矢量边界（BICUBIC 上采样 + 阈值）。"""
    h, w = mask.shape
    img = Image.fromarray((mask.astype(np.uint8) * 255), "L")
    big = img.resize((w * ss, h * ss), Image.BICUBIC)
    a = np.array(big).astype(np.float32) / 255.0
    return a > bias


def render(rgba_src, target_w, target_h, ss=SS, bias=0.42):
    src = np.array(rgba_src.convert("RGBA"))
    h, w = src.shape[:2]
    rgb = src[:, :, :3]
    alpha = src[:, :, 3]
    amask = alpha > 96
    if amask.sum() == 0:
        return Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))

    layers = _palette_merge(rgb, amask)
    W, H = w * ss, h * ss

    # 光照场（右上亮、左下暗）
    ya, xa = np.mgrid[0:H, 0:W]
    fx = xa / float(max(1, W - 1))
    fy = ya / float(max(1, H - 1))
    light = 1.0 + 0.30 * (fx - LIGHT_X) + 0.22 * (LIGHT_Y - fy)
    light = np.clip(light, 0.66, 1.26)

    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for cnt, color, mask in layers:
        sm = _smooth_mask(mask, ss, bias)
        if sm.sum() < 4:
            continue
        mimg = Image.fromarray((sm * 255).astype(np.uint8), "L")
        # 内缘阴影：只在内侧 3px 带内压暗
        er = np.array(mimg.filter(ImageFilter.MinFilter(7))).astype(np.float32) / 255.0
        inner = np.clip(sm.astype(np.float32) - er, 0, 1)
        inner = np.array(Image.fromarray((inner * 255).astype(np.uint8), "L")
                         .filter(ImageFilter.GaussianBlur(ss * 0.9))).astype(np.float32) / 255.0
        f = light * (1.0 - (1.0 - SHADE) * inner)
        base = np.array(color, np.float32)[None, None, :]
        lit = np.clip(base * f[:, :, None], 0, 255).astype(np.uint8)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        lay.paste(Image.fromarray(lit, "RGB"), (0, 0, W, H), mimg)
        canvas.alpha_composite(lay)

    out = canvas.resize((target_w, target_h), Image.LANCZOS)
    return out


def main():
    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import ws_tex

    path = "Wandering_Sword/Content/JH/Characters/ChangShengDian/BaiWeiYi_1/Textures/up.uexp"
    r = ws_tex.open_pak()
    img = ws_tex.extract(r.get(path))["image"].convert("RGBA")
    w, h = img.size
    cw, ch = w // 6, h // 8
    os.makedirs("out_tex/hdq", exist_ok=True)
    for ry, tag in [(4, "down"), (6, "up"), (0, "left"), (2, "right")]:
        fr = img.crop((0, ry * ch, cw, ry * ch + ch))
        a = np.array(fr)
        ys, xs = np.nonzero(a[:, :, 3] > 8)
        if len(ys) == 0:
            print("empty row", ry); continue
        fr = fr.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
        fr.resize((fr.width * 8, fr.height * 8), Image.NEAREST).save("out_tex/hdq/_src_%s.png" % tag)
        hd = render(fr, 160, 200)
        hd.save("out_tex/hdq/_bwyi_%s.png" % tag)
        print(tag, fr.size, "->", hd.size)

    # 拼个对比图
    tiles = []
    for tag in ("down", "left", "right", "up"):
        p = "out_tex/hdq/_bwyi_%s.png" % tag
        if os.path.exists(p):
            tiles.append((tag, Image.open(p).convert("RGBA")))
    if tiles:
        cols = len(tiles) * 2
        sheet = Image.new("RGB", (160 * cols, 200 + 8), (238, 228, 212))
        for i, (tag, im) in enumerate(tiles):
            src = Image.open("out_tex/hdq/_src_%s.png" % tag).convert("RGBA").resize((160, 200), Image.NEAREST)
            bgc = Image.new("RGB", (160, 200), (238, 228, 212)); bgc.paste(src, (0, 0), src)
            sheet.paste(bgc, (i * 2 * 160, 8))
            bg2 = Image.new("RGB", (160, 200), (238, 228, 212)); bg2.paste(im, (0, 0), im)
            sheet.paste(bg2, ((i * 2 + 1) * 160, 8))
        sheet.save("out_tex/hdq/_compare.png")
        print("compare ->", sheet.size)


if __name__ == "__main__":
    main()
