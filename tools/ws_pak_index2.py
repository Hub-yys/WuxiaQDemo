# -*- coding: utf-8 -*-
"""Parse the Wandering Sword pak index (UE4 pak v11, uncompressed index)."""
import os
import struct

PAK = r"E:\Steam\steamapps\common\Wandering Sword\Wandering_Sword\Content\Paks\Wandering_Sword-WindowsNoEditor.pak"
IDX_OFF = 5935743672
IDX_SIZE = 5929610

FILE_SIZE = os.path.getsize(PAK)


def read_fstring(buf, pos):
    (n,) = struct.unpack_from("<i", buf, pos)
    pos += 4
    if n == 0:
        return "", pos
    if n < 0:
        n = -n
        s = buf[pos:pos + n * 2].decode("utf-16-le", "replace")
        return s, pos + n * 2
    s = buf[pos:pos + n].decode("utf-8", "replace")
    return s, pos + n


def main():
    with open(PAK, "rb") as f:
        f.seek(IDX_OFF)
        buf = f.read(IDX_SIZE)

    print("index bytes:", len(buf))

    mount, pos = read_fstring(buf, 0)
    print("mount = %r  pos=%d" % (mount, pos))

    (num_entries,) = struct.unpack_from("<i", buf, pos)
    pos += 4
    print("num_entries =", num_entries)

    (seed,) = struct.unpack_from("<Q", buf, pos)
    pos += 8
    print("path_hash_seed = 0x%X" % seed)
    print("pos after seed =", pos)

    # v9+ stores bIndexIsFrozen as int32
    (frozen,) = struct.unpack_from("<i", buf, pos)
    print("\n[i32 @%d] = %d   <-- bIndexIsFrozen?" % (pos, frozen))
    print("next 64 bytes:", buf[pos + 4:pos + 68].hex())

    # Try interpreting next fields as int64 offsets and validate range
    print("\n--- int64 candidates from pos+4 ---")
    for k in range(6):
        o = pos + 4 + k * 8
        (v,) = struct.unpack_from("<q", buf, o)
        ok = "OK" if 0 < v < FILE_SIZE else "BAD"
        print("  +%2d -> %d  %s" % (k * 8, v, ok))

    # Scan index buffer for readable asset filenames
    print("\n--- scanning index for '.uasset' occurrences ---")
    needle = b".uasset\x00"
    hits = []
    start = 0
    while True:
        i = buf.find(needle, start)
        if i < 0:
            break
        hits.append(i)
        start = i + 1
        if len(hits) >= 8:
            break
    print("first hits:", hits)
    for h in hits[:5]:
        # walk back to a plausible length prefix / name start
        seg = buf[max(0, h - 120):h + 12]
        print("  @%d back: %r" % (h, seg[-90:]))


if __name__ == "__main__":
    main()
