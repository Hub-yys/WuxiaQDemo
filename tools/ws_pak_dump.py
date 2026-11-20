# -*- coding: utf-8 -*-
"""Dump bytes around the claimed pak index offset."""
import os
import struct

PAK = r"E:\Steam\steamapps\common\Wandering Sword\Wandering_Sword\Content\Paks\Wandering_Sword-WindowsNoEditor.pak"
IDX_OFF = 5935743672
IDX_SIZE = 5929610


def hexdump(buf, base, n=128):
    for i in range(0, min(len(buf), n), 16):
        chunk = buf[i:i + 16]
        hx = " ".join("%02x" % b for b in chunk)
        asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        print("%+5d  %s  %s" % (base + i, hx, asc))


def main():
    sz = os.path.getsize(PAK)
    print("file size:", sz)
    print("idx_off:", IDX_OFF, " idx_size:", IDX_SIZE)
    print("idx_off+idx_size:", IDX_OFF + IDX_SIZE)
    print("gap to EOF:", sz - (IDX_OFF + IDX_SIZE))

    with open(PAK, "rb") as f:
        for label, off in (
            ("at idx_off", IDX_OFF),
            ("idx_off-64", IDX_OFF - 64),
            ("at idx_off+idx_size", IDX_OFF + IDX_SIZE),
        ):
            f.seek(off)
            buf = f.read(128)
            print("\n--- %s (%d) ---" % (label, off))
            hexdump(buf, 0)

    # Try to see where a zlib stream actually starts near idx_off
    print("\n--- scanning for zlib header (78 xx) within +/-256 of idx_off ---")
    with open(PAK, "rb") as f:
        f.seek(IDX_OFF - 256)
        win = f.read(512)
    for i in range(len(win) - 2):
        if win[i] == 0x78 and win[i + 1] in (0x01, 0x5E, 0x9C, 0xDA):
            print("  zlib candidate at file offset %d (delta %+d)"
                  % (IDX_OFF - 256 + i, i - 256))


if __name__ == "__main__":
    main()
