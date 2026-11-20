# -*- coding: utf-8 -*-
"""Decompress the Wandering Sword pak index and dump its structure."""
import os
import struct
import zlib

PAK = r"E:\Steam\steamapps\common\Wandering Sword\Wandering_Sword\Content\Paks\Wandering_Sword-WindowsNoEditor.pak"
IDX_OFF = 5935743672
IDX_SIZE = 5929610


def read_index():
    with open(PAK, "rb") as f:
        f.seek(IDX_OFF)
        raw = f.read(IDX_SIZE)
    return raw


def try_zlib(raw):
    for label, data in (
        ("zlib", raw),
        ("raw-deflate", raw[2:]),
    ):
        try:
            return label, zlib.decompress(data)
        except Exception as exc:  # noqa: BLE001
            print("  %-12s failed: %s" % (label, exc))
    return None, None


def read_fstring(buf, pos):
    (n,) = struct.unpack_from("<i", buf, pos)
    pos += 4
    if n == 0:
        return "", pos
    if n < 0:
        n = -n
        s = buf[pos:pos + n * 2].decode("utf-16-le", "replace")
        pos += n * 2
    else:
        s = buf[pos:pos + n].decode("utf-8", "replace")
        pos += n
    return s, pos


def main():
    raw = read_index()
    print("raw index bytes:", len(raw))
    label, buf = try_zlib(raw)
    print("decompress via %s -> %s bytes" % (label, len(buf) if buf else None))
    if not buf:
        return

    print("\n--- first 96 bytes hex ---")
    for i in range(0, 96, 16):
        chunk = buf[i:i + 16]
        hx = " ".join("%02x" % b for b in chunk)
        asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        print("%+5d  %s  %s" % (i, hx, asc))

    pos = 0
    mount, pos = read_fstring(buf, pos)
    print("\nmount point = %r  (pos now %d)" % (mount, pos))

    print("\n--- bytes right after mount ---")
    print(buf[pos:pos + 48].hex())

    # hypothesis A: NumEntries then PathHashSeed
    (n_a,) = struct.unpack_from("<i", buf, pos)
    (seed_a,) = struct.unpack_from("<Q", buf, pos + 4)
    print("A) num_entries=%d  seed=0x%X" % (n_a, seed_a))

    # hypothesis B: PathHashSeed then NumEntries
    (seed_b,) = struct.unpack_from("<Q", buf, pos)
    (n_b,) = struct.unpack_from("<i", buf, pos + 8)
    print("B) seed=0x%X  num_entries=%d" % (seed_b, n_b))

    # Peek first filename for whichever looks sane
    for name, p in (("A", pos + 4 + 8), ("B", pos + 8 + 4)):
        try:
            s, q = read_fstring(buf, p)
            print("%s) first entry name guess = %r (ends at %d)" % (name, s[:80], q))
        except Exception as exc:  # noqa: BLE001
            print("%s) failed: %s" % (name, exc))


if __name__ == "__main__":
    main()
