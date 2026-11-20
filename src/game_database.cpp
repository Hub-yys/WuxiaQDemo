#include "game_database.h"

#include "utf8.h"

#include <godot_cpp/classes/file_access.hpp>
#include <godot_cpp/classes/json.hpp>
#include <godot_cpp/core/class_db.hpp>
#include <godot_cpp/variant/utility_functions.hpp>
#include <godot_cpp/variant/variant.hpp>

namespace godot {

void CangHaiDatabase::_bind_methods() {
	ClassDB::bind_method(D_METHOD("load_all", "base_dir"), &CangHaiDatabase::load_all, DEFVAL("res://data"));
	ClassDB::bind_method(D_METHOD("is_loaded"), &CangHaiDatabase::is_loaded);
	ClassDB::bind_method(D_METHOD("get_last_error"), &CangHaiDatabase::get_last_error);

	ClassDB::bind_method(D_METHOD("get_skill", "id"), &CangHaiDatabase::get_skill);
	ClassDB::bind_method(D_METHOD("get_item", "id"), &CangHaiDatabase::get_item);
	ClassDB::bind_method(D_METHOD("get_enemy", "id"), &CangHaiDatabase::get_enemy);
	ClassDB::bind_method(D_METHOD("get_npc", "id"), &CangHaiDatabase::get_npc);
	ClassDB::bind_method(D_METHOD("get_quest", "id"), &CangHaiDatabase::get_quest);
	ClassDB::bind_method(D_METHOD("get_dialogue", "id"), &CangHaiDatabase::get_dialogue);

	ClassDB::bind_method(D_METHOD("list_skills"), &CangHaiDatabase::list_skills);
	ClassDB::bind_method(D_METHOD("list_items"), &CangHaiDatabase::list_items);
	ClassDB::bind_method(D_METHOD("list_enemies"), &CangHaiDatabase::list_enemies);
	ClassDB::bind_method(D_METHOD("list_npcs"), &CangHaiDatabase::list_npcs);
	ClassDB::bind_method(D_METHOD("list_quests"), &CangHaiDatabase::list_quests);
	ClassDB::bind_method(D_METHOD("get_table_size", "table"), &CangHaiDatabase::get_table_size);
}

CangHaiDatabase::CangHaiDatabase() {}
CangHaiDatabase::~CangHaiDatabase() {}

// 读取一个 JSON 数组文件,按 "id" 字段塞进对应字典表
static bool load_table(const String &p_path, Dictionary &r_out, String &r_err) {
	if (!FileAccess::file_exists(p_path)) {
		r_err = u8("缺少数据文件: ") + p_path;
		return false;
	}
	Ref<FileAccess> f = FileAccess::open(p_path, FileAccess::READ);
	if (f.is_null()) {
		r_err = u8("无法打开: ") + p_path;
		return false;
	}
	String text = f->get_as_text();
	f->close();

	Ref<JSON> json;
	json.instantiate();
	Error err = json->parse(text);
	if (err != OK) {
		r_err = u8("JSON 解析失败 ") + p_path + " : " + json->get_error_message();
		return false;
	}

	Array arr = json->get_data();
	for (int i = 0; i < arr.size(); ++i) {
		if (arr[i].get_type() != Variant::DICTIONARY) {
			continue;
		}
		Dictionary entry = arr[i];
		if (!entry.has("id")) {
			continue;
		}
		String id = entry["id"];
		r_out[id] = entry;
	}
	return true;
}

bool CangHaiDatabase::load_all(const String &p_base_dir) {
	last_error = "";
	skills.clear();
	items.clear();
	enemies.clear();
	npcs.clear();
	quests.clear();
	dialogues.clear();

	bool ok = true;
	if (!load_table(p_base_dir + String("/skills.json"), skills, last_error)) ok = false;
	if (!load_table(p_base_dir + String("/items.json"), items, last_error)) ok = false;
	if (!load_table(p_base_dir + String("/enemies.json"), enemies, last_error)) ok = false;
	if (!load_table(p_base_dir + String("/npcs.json"), npcs, last_error)) ok = false;
	if (!load_table(p_base_dir + String("/quests.json"), quests, last_error)) ok = false;
	if (!load_table(p_base_dir + String("/dialogues.json"), dialogues, last_error)) ok = false;

	loaded = ok;
	if (!ok) {
		UtilityFunctions::printerr("[CangHaiDatabase] ", last_error);
	} else {
		UtilityFunctions::print(u8("[CangHaiDatabase] 数据加载完成: 招式 "), skills.size(),
				u8(" 物品 "), items.size(), u8(" 敌人 "), enemies.size(),
				" NPC ", npcs.size(), u8(" 任务 "), quests.size(), u8(" 对话 "), dialogues.size());
	}
	return ok;
}

Dictionary CangHaiDatabase::get_skill(const String &p_id) const {
	return skills.has(p_id) ? Dictionary(skills[p_id]) : Dictionary();
}
Dictionary CangHaiDatabase::get_item(const String &p_id) const {
	return items.has(p_id) ? Dictionary(items[p_id]) : Dictionary();
}
Dictionary CangHaiDatabase::get_enemy(const String &p_id) const {
	return enemies.has(p_id) ? Dictionary(enemies[p_id]) : Dictionary();
}
Dictionary CangHaiDatabase::get_npc(const String &p_id) const {
	return npcs.has(p_id) ? Dictionary(npcs[p_id]) : Dictionary();
}
Dictionary CangHaiDatabase::get_quest(const String &p_id) const {
	return quests.has(p_id) ? Dictionary(quests[p_id]) : Dictionary();
}
Dictionary CangHaiDatabase::get_dialogue(const String &p_id) const {
	return dialogues.has(p_id) ? Dictionary(dialogues[p_id]) : Dictionary();
}

Array CangHaiDatabase::list_skills() const { return skills.keys(); }
Array CangHaiDatabase::list_items() const { return items.keys(); }
Array CangHaiDatabase::list_enemies() const { return enemies.keys(); }
Array CangHaiDatabase::list_npcs() const { return npcs.keys(); }
Array CangHaiDatabase::list_quests() const { return quests.keys(); }

int64_t CangHaiDatabase::get_table_size(const String &p_table) const {
	if (p_table == "skills") return skills.size();
	if (p_table == "items") return items.size();
	if (p_table == "enemies") return enemies.size();
	if (p_table == "npcs") return npcs.size();
	if (p_table == "quests") return quests.size();
	if (p_table == "dialogues") return dialogues.size();
	return 0;
}

} // namespace godot
