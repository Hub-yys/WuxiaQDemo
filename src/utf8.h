#ifndef CANGHAI_UTF8_H
#define CANGHAI_UTF8_H

#include <godot_cpp/variant/string.hpp>

namespace godot {

// godot-cpp 的 String(const char*) 按 Latin-1 逐字节解释，不是 UTF-8。
// 源码里直接写的中文字面量会在运行时变成乱码
// （"沈青崖" 会变成 9 个码点而不是 3 个）。
//
// 本仓库所有非 ASCII 字符串一律经过 u8() 转换，例如：
//     _log(u8("战斗开始！"));
//
// tools/wrap_utf8.py 可自动完成包裹（幂等，可重复执行）。
inline String u8(const char *p_str) {
	if (p_str == nullptr) {
		return String();
	}
	return String::utf8(p_str);
}

} // namespace godot

#endif // CANGHAI_UTF8_H
