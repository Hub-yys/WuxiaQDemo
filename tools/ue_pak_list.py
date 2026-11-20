#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
UE4 .pak 读取器（只读，不修改游戏文件）

针对《逸剑风云决》实测的 pak 格式：
  - UE4 pak version 11
  - 索引明文（非 AES）
  - num_entries 之后有 8 字节 path_hash_seed 需跳过

用途：列出 pak 内资源路径，定位场景贴图后按需提取。
"""

import struct
import sys
import zlib
from pathlib import Path

PAK_MAGIC = 0x5A6F12E1


class PakReader:
    def __init__(self, path):
        self.path = Path(path)
        self.f = open(self.path, "rb")
        self.size = self.path.stat().st_size
        self.entries = []
        self._read_index()

    # ---------------------------------------------------------------
    def _find_footer(self):
        tail = min(65536, self.size)
        self.f.seek(self.size - tail)
        buf = self.f.read(tail)
        idx = buf.rfind(struct.pack("<I", PAK_MAGIC))
        if idx < 0:
            raise RuntimeError("not a standard UE4 pak")
        return buf, idx

    def _read_index(self):
        buf, idx = self._find_footer()
        self.version = struct.unpack_from("<i", buf, idx + 4)[0]
        self.index_off = struct.unpack_from("<q", buf, idx + 8)[0]
        self.index_size = struct.unpack_from("<q", buf, idx + 16)[0]
        self.footer_pos = self.size - min(65536, self.size) + idx

        if self.index_off <= 0 or self.index_size <= 0:
            raise RuntimeError("bad index offset/size")

        self.f.seek(self.index_off)
        raw = self.f.read(self.index_size)
        try:
            raw = zlib.decompress(raw)
        except Exception:
            pass

        mount_len = struct.unpack_from("<i", raw, 0)[0]
        if mount_len <= 0 or mount_len > 1024:
            raise RuntimeError("bad mount_len=%d" % mount_len)
        self.mount_point = raw[4:4 + mount_len].decode("utf-8", "replace").rstrip("\x00")

        pos = 4 + mount_len
        self.num_entries = struct.unpack_from("<i", raw, pos)[0]
        pos += 4

        # num_entries 后可能有 8 字节 path_hash_seed
        probe = struct.unpack_from("<i", raw, pos)[0]
        if probe < 0 or probe > 2048:
            pos += 8

        self._parse_entries(raw, pos)

    def _parse_entries(self, raw, pos):
        parsed = 0
        for _ in range(self.num_entries):
            try:
                nl = struct.unpack_from("<i", raw, pos)[0]
                if nl < 0 or nl > 2048:
                    break
                pos += 4
                name = raw[pos:pos + nl].decode("utf-8", "replace").rstrip("\x00")
                pos += nl

                e_off = struct.unpack_from("<q", raw, pos)[0]; pos += 8
                e_size = struct.unpack_from("<q", raw, pos)[0]; pos += 8
                e_usize = struct.unpack_from("<q", raw, pos)[0]; pos += 8
                e_method = struct.unpack_from("<i", raw, pos)[0]; pos += 4
                pos += 20  # sha1

                blocks = []
                if e_method != 0:
                    nb = (e_size + 65535) // 65536
                    for _b in range(nb):
                        b_off = struct.unpack_from("<q", raw, pos)[0]; pos += 8
                        b_end = struct.unpack_from("<q", raw, pos)[0]; pos += 8
                        blocks.append((b_off, b_end))

                if self.version >= 4:
                    pos += 1  # flags
                if self.version >= 8:
                    pos += 4  # compression block size

                self.entries.append({
                    "name": name,
                    "offset": e_off,
                    "size": e_size,
                    "usize": e_usize,
                    "method": e_method,
                    "blocks": blocks,
                })
                parsed += 1
            except struct.error:
                break
        return parsed

    # ---------------------------------------------------------------
    def read_entry(self, entry):
        if entry["method"] == 0:
            self.f.seek(entry["offset"])
            return self.f.read(entry["size"])
        out = bytearray()
        for (b_off, b_end) in entry["blocks"]:
            self.f.seek(b_off)
            comp = self.f.read(b_end - b_off)
            try:
                out += zlib.decompress(comp)
            except Exception:
                out += comp
        return bytes(out)

    def close(self):
        self.f.close()


def main():
    if len(sys.argv) < 2:
        print("usage: python ue_pak_list.py <pak> [keyword]")
        return 1
    pak = Path(sys.argv[1])
    kw = sys.argv[2].lower() if len(sys.argv) > 2 else None

    r = PakReader(pak)
    print("version     :", r.version)
    print("mount       :", r.mount_point)
    print("num_entries :", r.num_entries)
    print("parsed      :", len(r.entries))

    names = [e["name"] for e in r.entries]
    if kw:
        hit = [n for n in names if kw in n.lower()]
        print("match '%s': %d" % (kw, len(hit)))
        for n in hit[:300]:
            print("  " + n)
    r.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
