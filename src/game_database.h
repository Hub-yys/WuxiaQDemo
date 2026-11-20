#ifndef CANGHAI_GAME_DATABASE_H
#define CANGHAI_GAME_DATABASE_H

#include <godot_cpp/classes/ref_counted.hpp>
#include <godot_cpp/variant/dictionary.hpp>
#include <godot_cpp/variant/string.hpp>
#include <godot_cpp/variant/array.hpp>

namespace godot {

// 静态数据表:从 res://data/*.json 读取招式/物品/敌人/NPC/任务/对话。
// 全部查询为只读,返回 Dictionary 副本。
class CangHaiDatabase : public RefCounted {
	GDCLASS(CangHaiDatabase, RefCounted)

	Dictionary skills;
	Dictionary items;
	Dictionary enemies;
	Dictionary npcs;
	Dictionary quests;
	Dictionary dialogues;
	bool loaded = false;
	String last_error;

protected:
	static void _bind_methods();

public:
	CangHaiDatabase();
	~CangHaiDatabase();

	bool load_all(const String &p_base_dir = "res://data");
	bool is_loaded() const { return loaded; }
	String get_last_error() const { return last_error; }

	Dictionary get_skill(const String &p_id) const;
	Dictionary get_item(const String &p_id) const;
	Dictionary get_enemy(const String &p_id) const;
	Dictionary get_npc(const String &p_id) const;
	Dictionary get_quest(const String &p_id) const;
	Dictionary get_dialogue(const String &p_id) const;

	Array list_skills() const;
	Array list_items() const;
	Array list_enemies() const;
	Array list_npcs() const;
	Array list_quests() const;

	int64_t get_table_size(const String &p_table) const;
};

} // namespace godot

#endif // CANGHAI_GAME_DATABASE_H
