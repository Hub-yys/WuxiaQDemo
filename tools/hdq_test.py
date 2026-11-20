# -*- coding: utf-8 -*-
"""对比 4 种「像素 -> HD」方案，选最好的再全量做。"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageFilter, ImageEnhance
import ws_tex


def load_frame(rel, row, col=0, rows=8, cols=6):
    r = ws_tex.open_pak()
    img = ws_tex.extract(r.get(rel))["image"].convert("RGBA")
    w, h = img.size
    cw, ch = w // cols, h // rows
    fr = img.crop((col * cw, row * ch, col * cw + cw, row * ch + ch))
    a = np.array(fr)
    ys, xs = np.nonzero(a[:, :, 3] > 8)
    return fr.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))


def v_nearest(im, tw, th):
    return im.resize((tw, th), Image.NEAREST)


def v_bicubic(im, tw, th):
    """整体 BICUBIC 上采样：颜色连续，边缘柔和（真 HD 感）。"""
    big = im.resize((im.width * 8, im.height * 8), Image.BICUBIC)
    # 轻微中值平滑去掉插值毛刺，再锐化回细节
    rgb = big.convert("RGB").filter(ImageFilter.SMOOTH)
    rgb = rgb.filter(ImageFilter.UnsharpMask(radius=3, percent=55, threshold=2))
    out = rgb.convert("RGBA")
    out.putalpha(big.getchannel("A").filter(ImageFilter.GaussianBlur(1.2)))
    return out.resize((tw, th), Image.LANCZOS)


def v_cel(im, tw, th, levels=20):
    """BICUBIC + 分级（cel-shading）：色阶收窄但边界仍平滑。"""
    big = im.resize((im.width * 8, im.height * 8), Image.BICUBIC)
    rgb = big.convert("RGB")
    a = np.array(rgb).astype(np.float32)
    step = 255.0 / levels
    a = np.round(a / step) * step
    rgb = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")
    rgb = rgb.filter(ImageFilter.GaussianBlur(0.8))
    out = rgb.convert("RGBA")
    out.putalpha(big.getchannel("A").filter(ImageFilter.GaussianBlur(1.0)))
    return out.resize((tw, th), Image.LANCZOS)


def v_flat(im, tw, th):
    """逐色层：纯平色 + 平滑边界（不加深，避免上一层那版的糊）。"""
    src = np.array(im)
    h, w = src.shape[:2]
    rgb = src[:, :, :3].astype(np.int32)
    al = src[:, :, 3] > 96
    sel = rgb.reshape(-1, 3)[al.reshape(-1)]
    colors, counts = np.unique(sel, axis=0, return_counts=True)
    order = np.argsort(-counts)
    colors, counts = colors[order], counts[order]
    SS = 8
    W, H = w * SS, h * SS
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # 直接按「最近色」整体归类，再逐层画
    pal = colors[:24]
    d = ((rgb[:, :, None, :] - pal[None, None, :, :]) ** 2).sum(axis=3)
    idx = d.argmin(axis=2)
    for gi in range(len(pal)):
        m = ((idx == gi) & al)
        cnt = int(m.sum())
        if cnt < 10:
            continue
        big = Image.fromarray((m * 255).astype(np.uint8), "L").resize((W, H), Image.BICUBIC)
        mm = np.array(big) > 110
        mi = Image.fromarray((mm * 255).astype(np.uint8), "L")
        lay = Image.new("RGBA", (W, H), tuple(int(v) for v in pal[gi]) + (255,))
        canvas.alpha_composite(Image.composite(lay, Image.new("RGBA", (W, H), (0, 0, 0, 0)), mi))
    # 外轮廓：alpha 膨胀一圈压暗
    arr = np.array(canvas)
    a = Image.fromarray(arr[:, :, 3], "L")
    dil = np.array(a.filter(ImageFilter.MaxFilter(5))).astype(np.float32)
    ring = np.clip(dil - np.array(a).astype(np.float32), 0, 255) / 255.0
    halo = Image.new("RGBA", (W, H), (28, 22, 18, 255))
    canvas.alpha_composite(Image.composite(halo, Image.new("RGBA", (W, H), (0, 0, 0, 0)),
                                          Image.fromarray((ring * 255).astype(np.uint8), "L")))
    return canvas.resize((tw, th), Image.LANCZOS)


def main():
    rel = "Wandering_Sword/Content/JH/Characters/ChangShengDian/BaiWeiYi_1/Textures/up.uexp"
    fr = load_frame(rel, 4)
    TW, TH = 160, 200
    variants = [("nearest", v_nearest(fr, TW, TH)), ("bicubic", v_bicubic(fr, TW, TH)),
                ("cel", v_cel(fr, TW, TH)), ("flat", v_flat(fr, TW, TH))]
    os.makedirs("out_tex/hdq", exist_ok=True)
    sheet = Image.new("RGB", (TW * 4, TH + 20), (238, 228, 212))
    from PIL import ImageDraw
    d = ImageDraw.Draw(sheet)
    for i, (name, im) in enumerate(variants):
        bg = Image.new("RGB", (TW, TH), (238, 228, 212))
        bg.paste(im, (0, 0), im)
        sheet.paste(bg, (i * TW, 20))
        d.text((i * TW + 4, 4), name, fill=(150, 0, 0))
    sheet.save("out_tex/hdq/_variants.png")
    print("out_tex/hdq/_variants.png", sheet.size)


if __name__ == "__main__":
    main()
