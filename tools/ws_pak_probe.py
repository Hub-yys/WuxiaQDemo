# -*- coding: utf-8 -*-
"""Probe the Wandering Sword UE4 pak footer."""
import os
import struct

PAK = r"E:\Steam\steamapps\common\Wandering Sword\Wandering_Sword\Content\Paks\Wandering_Sword-WindowsNoEditor.pak"

def main():
    sz = os.path.getsize(PAK)
    print("file size:", sz)

    with open(PAK, "rb") as f:
        f.seek(sz - 512)
        tail = f.read(512)

    magic = struct.pack("<I", 0x5A6F12E1)
    idx = tail.find(magic)
    print("magic found in tail at", idx, "=> dist from EOF:", 512 - idx)

    print("\n--- last 256 bytes as hex ---")
    for i in range(256, 512, 16):
        chunk = tail[i:i + 16]
        hx = " ".join("%02x" % b for b in chunk)
        asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        print("%+5d  %s  %s" % (i - 512, hx, asc))

    # The magic sits 204 bytes before EOF per earlier run; footer layout is
    # magic(u32) version(i32) index_offset(i64) index_size(i64) index_hash(20)
    # followed by encrypted-index flag or compression method name.
    with open(PAK, "rb") as f:
        f.seek(sz - 204)
        foot = f.read(204)
    m, ver, off, size = struct.unpack("<Iiqq", foot[:24])
    h = foot[24:44]
    print("\n--- footer at EOF-204 ---")
    print("magic  = 0x%08X" % m)
    print("version= %d" % ver)
    print("index_offset = %d" % off)
    print("index_size   = %d" % size)
    print("index_hash   = %s" % h.hex())
    rest = foot[44:]
    print("rest after hash (%d bytes): %r" % (len(rest), rest[:64]))
    print("expected end of index at:", off + size, " file size:", sz)


if __name__ == "__main__":
    main()
