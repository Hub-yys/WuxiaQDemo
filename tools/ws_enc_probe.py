# -*- coding: utf-8 -*-
"""Dump encoded pak-entry buffers at a few indices so the bit layout can be verified."""
import os
import struct

PAK = r"E:\Steam\steamapps\common\Wandering Sword\Wandering_Sword\Content\Paks\Wandering_Sword-WindowsNoEditor.pak"
IDX_OFF = 5935743672
IDX_SIZE = 5929610


def read_encoded():
    with open(PAK, "rb") as f:
        f.seek(IDX_OFF)
        buf = f.read(IDX_SIZE)
    # header: mount fstring + i32 num + u64 seed + i32 + i64 + i64 + 20 + i32 + i64 + i64 + 20 + i32
    pos = 0
    (n,) = struct.unpack_from("<i", buf, pos)
    pos += 4 + n
    pos += 4          # num_entries
    pos += 8          # seed
    pos += 4          # has path hash
    pos += 8 + 8 + 20  # path hash off/size/hash
    pos += 4          # has full dir
    pos += 8 + 8 + 20  # full dir off/size/hash
    (enc_size,) = struct.unpack_from("<i", buf, pos)
    pos += 4
    print("encoded buffer at index+%d, size %d" % (pos, enc_size))
    return buf[pos:pos + enc_size]


def hexdump(buf, base, n=64):
    for i in range(0, min(len(buf), n), 16):
        chunk = buf[i:i + 16]
        hx = " ".join("%02x" % b for b in chunk)
        asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        print("  %+5d  %s  %s" % (base + i, hx, asc))


def main():
    enc = read_encoded()
    print("len:", len(enc))

    for idx in (0, 16, 32, 48, 1472, 5080):
        print("\n=== entry byte-offset %d ===" % idx)
        hexdump(enc, idx, 48)
        # candidate layouts
        v0, v1, v2, v3 = struct.unpack_from("<IIII", enc, idx)
        v0_64 = struct.unpack_from("<Q", enc, idx)[0]
        print("  u32 x4 : %08X %08X %08X %08X" % (v0, v1, v2, v3))
        print("  u64    : %d" % v0_64)
        print("  bits v0: low6=%d cnt16=%d mid=%d" %
              (v0 & 0x3f, (v0 >> 6) & 0xffff, (v0 >> 22) & 0x3ff))
        print("  v1 as off : %d   v2 as size: %d" % (v1, v2))
        print("  v0 as off : %d   v1 as size: %d" % (v0, v1))


if __name__ == "__main__":
    main()
