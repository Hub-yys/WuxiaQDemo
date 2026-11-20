#ifndef CANGHAI_GAME_STATE_H
#define CANGHAI_GAME_STATE_H

#include <godot_cpp/classes/node.hpp>
#include <godot_cpp/variant/array.hpp>
#include <godot_cpp/variant/dictionary.hpp>
#include <godot_cpp/variant/string.hpp>

#include "utf8.h"

namespace godot {

// 全局存档/状态: 属性、背包、任务标记、队伍
class CangHaiGameState : public Node {
	GDCLASS(CangHaiGameState, Node)

	int64_t hp = 60;
	int64_t max_hp = 60;
	int64_t mp = 20;
	int64_t max_mp = 20;
	int64_t silver = 50;
	int64_t level = 1;
	int64_t exp = 0;
	String player_name = u8("沈青崖");

	Array flags;      // 剧情标记
	Dictionary items; // 物品 id -> 数量
	Array party;      // 队友 id

protected:
	static void _bind_methods();

public:
	CangHaiGameState();
	~CangHaiGameState();

	void set_flag(const String &p_flag, bool p_value);
	bool get_flag(const String &p_flag) const;

	void add_item(const String &p_id, int64_t p_count = 1);
	int64_t get_item_count(const String &p_id) const;
	bool consume_item(const String &p_id, int64_t p_count = 1);

	void add_silver(int64_t p_amount);
	void add_exp(int64_t p_amount);
	void heal_all();

	Dictionary to_dict() const;
	void from_dict(const Dictionary &p_data);

	// --- 属性访问器 ---
	void set_hp(int64_t p_v) { hp = p_v; }
	int64_t get_hp() const { return hp; }
	void set_max_hp(int64_t p_v) { max_hp = p_v; }
	int64_t get_max_hp() const { return max_hp; }
	void set_mp(int64_t p_v) { mp = p_v; }
	int64_t get_mp() const { return mp; }
	void set_max_mp(int64_t p_v) { max_mp = p_v; }
	int64_t get_max_mp() const { return max_mp; }
	void set_silver(int64_t p_v) { silver = p_v; }
	int64_t get_silver() const { return silver; }
	void set_level(int64_t p_v) { level = p_v; }
	int64_t get_level() const { return level; }
	void set_exp(int64_t p_v) { exp = p_v; }
	int64_t get_exp() const { return exp; }
	void set_player_name(const String &p_v) { player_name = p_v; }
	String get_player_name() const { return player_name; }
	Array get_flags() const { return flags; }
	Dictionary get_items() const { return items; }
	Array get_party() const { return party; }
};

} // namespace godot

#endif // CANGHAI_GAME_STATE_H
