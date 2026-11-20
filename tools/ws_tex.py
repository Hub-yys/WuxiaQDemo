# -*- coding: utf-8 -*-
"""UE4 UTexture2D .uexp decoder.

Layout of a cooked UTexture2D payload (as observed in Wandering Sword, pak v11):
    <asset name / object refs ...>            variable-length prologue
    int32 SizeX                               e.g. 600
    int32 SizeY                               e.g. 400
    int32 NumSlices                           1
    int32 NameLen                             12  (== len("PF_B8G8R8A8") + 1)
    char[] PixelFormatName                    b"PF_B8G8R8A8\0"
    ... small trailer (flags, num mips, etc.) ...
    raw mip0 pixels                           SizeX*SizeY*bytes_per_pixel

Rather than decode UE's full FTexturePlatformData, we anchor on the
`int32 SizeX, int32 SizeY, int32 NumSlices, int32 NameLen, b"PF_..."` tuple,
then take the LAST (SizeX*SizeY*bytes_per_pixel) bytes of the .uexp file
(a cooked texture stores its single largest mip at the tail).
"""
import os
import struct

import repak
from PIL import Image
import texture2ddecoder

PAK = r"E:\Steam\steamapps\common\Wandering Sword\Wandering_Sword\Content\Paks\Wandering_Sword-WindowsNoEditor.pak"

# UE4 EPixelFormat -> (name, bytes per pixel for uncompressed /// block_bytes for BC)
PIXEL_FORMATS = {
    2: ("PF_B8G8R8A8", 4, "bgra"),
    3: ("PF_G8", 1, "g8"),
    27: ("PF_A8", 1, "g8"),
    37: ("PF_R8G8B8A8", 4, "rgba"),
    38: ("PF_A8R8G8B8", 4, "argb"),
    5: ("PF_DXT1", None, "bc1"),
    7: ("PF_DXT5", None, "bc3"),
    23: ("PF_BC5", None, "bc5"),
    39: ("PF_BC4", None, "bc4"),
    56: ("PF_BC7", None, "bc7"),
}


def find_header(d):
    """Anchor on b'PF_' with the SizeX/SizeY/NumSlices/NameLen tuple before it."""
    start = 0
    while True:
        p = d.find(b"PF_", start)
        if p < 0:
            return None
        start = p + 1
        if p < 16:
            continue
        name_len = struct.unpack_from("<i", d, p - 4)[0]
        end = d.find(b"\x00", p)
        if end < 0:
            continue
        name = d[p:end].decode("ascii", "ignore")
        if name_len != len(name) + 1:
            continue
        num_slices = struct.unpack_from("<i", d, p - 8)[0]
        size_y = struct.unpack_from("<i", d, p - 12)[0]
        size_x = struct.unpack_from("<i", d, p - 16)[0]
        if not (4 <= size_x <= 8192 and 4 <= size_y <= 8192):
            continue
        if not (1 <= num_slices <= 8):
            continue
        return {
            "x": size_x, "y": size_y, "slices": num_slices,
            "name": name, "name_off": p, "end_of_name": end,
        }
    return None


def enum_for_name(name):
    for k, (n, bpp, dec) in PIXEL_FORMATS.items():
        if n == name:
            return k
    return None


def extract(d):
    h = find_header(d)
    if not h:
        return None
    w, ht, nm = h["x"], h["y"], h["name"]
    pf = enum_for_name(nm)
    if pf is None:
        return {"w": w, "h": ht, "fmt": nm, "error": "unsupported format", "header": h}
    _, bpp, dec = PIXEL_FORMATS[pf]
    if bpp:
        need = w * ht * bpp
    elif dec in ("bc1", "bc4"):
        need = max(1, (w + 3) // 4) * max(1, (ht + 3) // 4) * 8
    else:
        need = max(1, (w + 3) // 4) * max(1, (ht + 3) // 4) * 16
    if len(d) < need:
        return {"w": w, "h": ht, "fmt": nm, "error": "file too small",
                "have": len(d), "need": need}
    payload = d[len(d) - need:]

    if dec == "bgra":
        img = Image.frombytes("RGBA", (w, ht), payload, "raw", "BGRA")
    elif dec == "rgba":
        img = Image.frombytes("RGBA", (w, ht), payload, "raw", "RGBA")
    elif dec == "argb":
        img = Image.frombytes("RGBA", (w, ht), payload, "raw", "ARGB")
    elif dec == "g8":
        img = Image.frombytes("L", (w, ht), payload).convert("RGBA")
    elif dec == "bc1":
        img = Image.frombytes("RGBA", (w, ht), texture2ddecoder.decode_bc1(payload, w, ht), "raw", "BGRA")
    elif dec == "bc3":
        img = Image.frombytes("RGBA", (w, ht), texture2ddecoder.decode_bc3(payload, w, ht), "raw", "BGRA")
    elif dec == "bc5":
        img = Image.frombytes("RGBA", (w, ht), texture2ddecoder.decode_bc5(payload, w, ht), "raw", "BGRA")
    elif dec == "bc7":
        img = Image.frombytes("RGBA", (w, ht), texture2ddecoder.decode_bc7(payload, w, ht), "raw", "BGRA")
    else:
        return {"w": w, "h": ht, "fmt": nm, "error": "decoder missing"}
    return {"w": w, "h": ht, "fmt": nm, "image": img, "header": h,
            "payload_offset": len(d) - need}


def open_pak():
    return repak.PakBuilder().reader(PAK)


def main():
    r = open_pak()
    base = "Wandering_Sword/Content/JH/Characters/DongWu/Lang/Textures/"
    for fn in ("Lang.uexp", "Lang_Sprite_0.uexp", "Lang_Sprite_1.uexp"):
        d = r.get(base + fn)
        res = extract(d)
        print("=== %-22s %d bytes" % (fn, len(d)))
        if res is None:
            print("    no header found")
            continue
        if "error" in res:
            print("    %dx%d %s -> ERROR %s" % (res["w"], res["h"], res["fmt"], res["error"]))
            continue
        print("    %dx%d %s payload@%d" % (res["w"], res["h"], res["fmt"], res["payload_offset"]))
        os.makedirs("out_tex", exist_ok=True)
        path = "out_tex/" + fn.replace(".uexp", ".png")
        res["image"].save(path)
        print("    saved", path)


if __name__ == "__main__":
    main()
