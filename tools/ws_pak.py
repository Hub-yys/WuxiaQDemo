# -*- coding: utf-8 -*-
"""Wandering Sword pak v11 reader: split index (primary + path hash + full dir + encoded entries).

UE4 v10+ index layout (primary index at PakInfo.IndexOffset):
    FString   MountPoint
    int32     NumEntries
    uint64    PathHashSeed
    int32     bHasPathHashIndex
    int64     PathHashIndexOffset
    int64     PathHashIndexSize
    uint8[20] PathHashIndexHash
    int32     bHasFullDirectoryIndex
    int64     FullDirectoryIndexOffset
    int64     FullDirectoryIndexSize
    uint8[20] FullDirectoryIndexHash
    int32     EncodedPakEntriesSize
    uint8[]   EncodedPakEntries
"""
import os
import struct
import zlib

PAK = r"E:\Steam\steamapps\common\Wandering Sword\Wandering_Sword\Content\Paks\Wandering_Sword-WindowsNoEditor.pak"


class FArchive:
    def __init__(self, buf, pos=0):
        self.buf = buf
        self.pos = pos

    def i32(self):
        (v,) = struct.unpack_from("<i", self.buf, self.pos)
        self.pos += 4
        return v

    def u32(self):
        (v,) = struct.unpack_from("<I", self.buf, self.pos)
        self.pos += 4
        return v

    def i64(self):
        (v,) = struct.unpack_from("<q", self.buf, self.pos)
        self.pos += 8
        return v

    def raw(self, n):
        v = self.buf[self.pos:self.pos + n]
        self.pos += n
        return v

    def fstring(self):
        n = self.i32()
        if n == 0:
            return ""
        if n < 0:
            n = -n
            s = self.buf[self.pos:self.pos + n * 2].decode("utf-16-le", "replace")
            self.pos += n * 2
            return s.rstrip("\x00")
        s = self.buf[self.pos:self.pos + n].decode("utf-8", "replace")
        self.pos += n
        return s.rstrip("\x00")


# Pak entry flags
FLAG_ENCRYPTED = 0x01
FLAG_DELETED = 0x02


def decode_pak_entry(data, pos):
    """Decode one encoded pak entry. Returns (offset, size, compressed_size, method_index, encrypted, blocks) and new pos."""
    ar = FArchive(data, pos)
    value = ar.u32()

    compression_block_size = value & 0x3F
    compression_block_count = (value >> 6) & 0xFFFF
    compression_block_size = (value >> 6) & 0x3FFFFF if False else compression_block_size
    # Official layout (UE4 FPakEntry::DecodePakEntry):
    #   CompressionBlockSize  = Value & 0x3f
    #   CompressionBlocksCount= (Value >> 6) & 0xffff
    #   CompressionMethodIndex= ((Value >> 23) & 0x3f) - 1
    #   bEncrypted            = (Value >> 22) & 1
    #   CompressionBlockSize   = Value & 0x3fffff  (when bit 0x3f set differently)
    return value


def parse_primary_index(pak):
    with open(pak, "rb") as f:
        f.seek(5935743672)
        buf = f.read(5929610)

    ar = FArchive(buf, 0)
    mount = ar.fstring()
    num_entries = ar.i32()
    seed = struct.unpack_from("<Q", buf, ar.pos)[0]
    ar.pos += 8

    has_path_hash = ar.i32()
    path_hash_off = ar.i64()
    path_hash_size = ar.i64()
    path_hash_hash = ar.raw(20)

    has_full_dir = ar.i32()
    full_dir_off = ar.i64()
    full_dir_size = ar.i64()
    full_dir_hash = ar.raw(20)

    encoded_size = ar.i32()
    encoded_off = ar.pos

    return {
        "buf": buf,
        "mount": mount,
        "num_entries": num_entries,
        "seed": seed,
        "has_path_hash": has_path_hash,
        "path_hash_off": path_hash_off,
        "path_hash_size": path_hash_size,
        "has_full_dir": has_full_dir,
        "full_dir_off": full_dir_off,
        "full_dir_size": full_dir_size,
        "encoded_size": encoded_size,
        "encoded_off_in_index": encoded_off,
        "encoded": buf[encoded_off:encoded_off + encoded_size],
    }


def parse_full_directory_index(pak, off, size):
    """Returns dict: 'dir/name' -> entry index (int32)."""
    with open(pak, "rb") as f:
        f.seek(off)
        buf = f.read(size)

    ar = FArchive(buf, 0)
    num_dirs = ar.i32()
    files = {}
    for _ in range(num_dirs):
        dir_name = ar.fstring()
        num_files = ar.i32()
        for _ in range(num_files):
            fname = ar.fstring()
            loc = ar.i32()
            files[dir_name + fname] = loc
    return files, ar.pos, len(buf)


def main():
    info = parse_primary_index(PAK)
    print("mount:", repr(info["mount"]))
    print("num_entries:", info["num_entries"])
    print("seed: 0x%X" % info["seed"])
    print("path_hash_index: off=%d size=%d" % (info["path_hash_off"], info["path_hash_size"]))
    print("full_dir_index:  off=%d size=%d" % (info["full_dir_off"], info["full_dir_size"]))
    print("encoded entries: size=%d at index+%d" % (info["encoded_size"], info["encoded_off_in_index"]))

    files, consumed, total = parse_full_directory_index(
        PAK, info["full_dir_off"], info["full_dir_size"])
    print("\nfull_dir parsed: %d files, consumed %d / %d bytes" % (len(files), consumed, total))
    print("\n--- sample paths ---")
    for i, k in enumerate(list(files)[:30]):
        print("  %s  -> entry %d" % (k, files[k]))


if __name__ == "__main__":
    main()
