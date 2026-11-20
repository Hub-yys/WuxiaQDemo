# -*- coding: utf-8 -*-
"""Empirically settle the pak-entry field layout by testing candidate offsets."""
import os
import struct

PAK = r"E:\Steam\steamapps\common\Wandering Sword\Wandering_Sword\Content\Paks\Wandering_Sword-WindowsNoEditor.pak"
IDX_OFF = 5935743672
IDX_SIZE = 5929610
UASSET_MAGIC = b"\x9e\x2a\x83\xc1"


def load_index():
    with open(PAK, "rb") as f:
        f.seek(IDX_OFF)
        return f.read(IDX_SIZE)


def header_info(buf):
    pos = 0
    (n,) = struct.unpack_from("<i", buf, pos)
    pos += 4 + n
    pos += 4          # num_entries
    pos += 8          # seed
    pos += 4          # has path hash
    path_hash_off, path_hash_size = struct.unpack_from("<qq", buf, pos)
    pos += 16 + 20
    pos += 4          # has full dir
    full_off, full_size = struct.unpack_from("<qq", buf, pos)
    pos += 16 + 20
    (enc_size,) = struct.unpack_from("<i", buf, pos)
    pos += 4
    return {
        "path_hash_off": path_hash_off, "path_hash_size": path_hash_size,
        "full_off": full_off, "full_size": full_size,
        "enc_size": enc_size, "enc_pos": pos,
    }


def read_fstring(buf, pos):
    (n,) = struct.unpack_from("<i", buf, pos)
    pos += 4
    if n == 0:
        return "", pos
    if n < 0:
        n = -n
        return buf[pos:pos + n * 2].decode("utf-16-le", "replace").rstrip("\x00"), pos + n * 2
    return buf[pos:pos + n].decode("utf-8", "replace").rstrip("\x00"), pos + n


def main():
    with open(PAK, "rb") as f:
        head = f.read(64)
        data_probe = {}

    print("pak first 64 bytes:", head[:32].hex())

    buf = load_index()
    info = header_info(buf)
    enc = buf[info["enc_pos"]:info["enc_pos"] + info["enc_size"]]
    print("encoded size:", len(enc), " divisible by 16:", len(enc) % 16)

    # distinct flags words
    words = struct.unpack_from("<%dI" % (96 // 4), enc, 0)
    print("first 24 u32:", ["%08X" % w for w in words])

    # Test candidate interpretations for first 6 entries using on-disk data
    with open(PAK, "rb") as f:
        for i in range(6):
            base = i * 16
            w0, w1, w2, w3 = struct.unpack_from("<IIII", enc, base)
            print("\n--- entry slot %d (byte %d) ---" % (i, base))
            print("  w0=%08X w1=%d w2=%d w3=%d" % (w0, w1, w2, w3))
            for label, off in (("w1", w1), ("w2", w2), ("w3", w3)):
                if off + 4 > os.path.getsize(PAK):
                    continue
                f.seek(off)
                b = f.read(8)
                tag = "UASSET" if b[:4] == UASSET_MAGIC else ""
                print("    offset=%-10d bytes=%s %s" % (off, b.hex(), tag))


if __name__ == "__main__":
    main()
