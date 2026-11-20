#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把 C++ 源码里所有含非 ASCII 的字符串字面量包上 u8(...)。

背景：godot-cpp 的 String(const char*) 构造按 Latin-1 解释字节，
      源码里的中文字面量在运行时会变成乱码。
      统一改用 String::utf8() 解码（见 src/utf8.h 的 u8() 辅助函数）。

本脚本可重复执行（幂等）：已经包了 u8(...) 的字面量会被跳过。
用法：python tools/wrap_utf8.py [--check]
"""

import re
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent / "src"

# 匹配字符串字面量（不含原始字符串），并跳过已包裹 u8( 的情况
TOKEN = re.compile(r'(u8\()?"(?:[^"\\]|\\.)*"')


def has_non_ascii(text: str) -> bool:
    return any(ord(ch) > 127 for ch in text)


def process(path: pathlib.Path, check_only: bool) -> int:
    src = path.read_text(encoding="utf-8")
    changed = 0

    def repl(m: re.Match) -> str:
        nonlocal changed
        if m.group(1):  # 已经是 u8("...")
            return m.group(0)
        lit = m.group(2) if m.group(2) else m.group(0)
        if not has_non_ascii(lit):
            return m.group(0)
        changed += 1
        return "u8(" + lit + ")"

    # 只替换第 2 组为空、整体是字面量的情况
    def repl2(m: re.Match) -> str:
        nonlocal changed
        if m.group(1):
            return m.group(0)
        lit = m.group(0)
        if not has_non_ascii(lit):
            return m.group(0)
        changed += 1
        return "u8(" + lit + ")"

    out = TOKEN.sub(repl2, src)

    if changed and not check_only:
        path.write_text(out, encoding="utf-8", newline="\n")
    return changed


def main() -> int:
    check_only = "--check" in sys.argv
    total = 0
    files = 0
    for p in sorted(ROOT.rglob("*")):
        if p.suffix not in (".cpp", ".h"):
            continue
        n = process(p, check_only)
        if n:
            files += 1
            total += n
            print(f"  {p.relative_to(ROOT)}: {n} 处")

    action = "待处理" if check_only else "已包裹"
    print(f"\n{action} {total} 处中文字面量，涉及 {files} 个文件")
    if check_only and total:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
