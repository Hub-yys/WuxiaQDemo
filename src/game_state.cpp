#include "game_state.h"

#include <godot_cpp/core/class_db.hpp>
#include <godot_cpp/variant/utility_functions.hpp>

namespace godot {

void CangHaiGameState::_bind_methods() {
	ClassDB::bind_method(D_METHOD("set_flag", "flag", "value"), &CangHaiGameState::set_flag);
	ClassDB::bind_method(D_METHOD("get_flag", "flag"), &CangHaiGameState::get_flag);
	ClassDB::bind_method(D_METHOD("add_item", "id", "count"), &CangHaiGameState::add_item, DEFVAL(1));
	ClassDB::bind_method(D_METHOD("get_item_count", "id"), &CangHaiGameState::get_item_count);
	ClassDB::bind_method(D_METHOD("consume_item", "id", "count"), &CangHaiGameState::consume_item, DEFVAL(1));
	ClassDB::bind_method(D_METHOD("add_silver", "amount"), &CangHaiGameState::add_silver);
	ClassDB::bind_method(D_METHOD("add_exp", "amount"), &CangHaiGameState::add_exp);
	ClassDB::bind_method(D_METHOD("heal_all"), &CangHaiGameState::heal_all);

	ClassDB::bind_method(D_METHOD("get_hp"), &CangHaiGameState::get_hp);
	ClassDB::bind_method(D_METHOD("set_hp", "v"), &CangHaiGameState::set_hp);
	ADD_PROPERTY(PropertyInfo(Variant::INT, "hp"), "set_hp", "get_hp");

	ClassDB::bind_method(D_METHOD("get_max_hp"), &CangHaiGameState::get_max_hp);
	ClassDB::bind_method(D_METHOD("set_max_hp", "v"), &CangHaiGameState::set_max_hp);
	ADD_PROPERTY(PropertyInfo(Variant::INT, "max_hp"), "set_max_hp", "get_max_hp");

	ClassDB::bind_method(D_METHOD("get_mp"), &CangHaiGameState::get_mp);
	ClassDB::bind_method(D_METHOD("set_mp", "v"), &CangHaiGameState::set_mp);
	ADD_PROPERTY(PropertyInfo(Variant::INT, "mp"), "set_mp", "get_mp");

	ClassDB::bind_method(D_METHOD("get_max_mp"), &CangHaiGameState::get_max_mp);
	ClassDB::bind_method(D_METHOD("set_max_mp", "v"), &CangHaiGameState::set_max_mp);
	ADD_PROPERTY(PropertyInfo(Variant::INT, "max_mp"), "set_max_mp", "get_max_mp");

	ClassDB::bind_method(D_METHOD("get_silver"), &CangHaiGameState::get_silver);
	ClassDB::bind_method(D_METHOD("set_silver", "v"), &CangHaiGameState::set_silver);
	ADD_PROPERTY(PropertyInfo(Variant::INT, "silver"), "set_silver", "get_silver");

	ClassDB::bind_method(D_METHOD("get_level"), &CangHaiGameState::get_level);
	ClassDB::bind_method(D_METHOD("set_level", "v"), &CangHaiGameState::set_level);
	ADD_PROPERTY(PropertyInfo(Variant::INT, "level"), "set_level", "get_level");

	ClassDB::bind_method(D_METHOD("get_exp"), &CangHaiGameState::get_exp);
	ClassDB::bind_method(D_METHOD("set_exp", "v"), &CangHaiGameState::set_exp);
	ADD_PROPERTY(PropertyInfo(Variant::INT, "exp"), "set_exp", "get_exp");

	ClassDB::bind_method(D_METHOD("get_player_name"), &CangHaiGameState::get_player_name);
	ClassDB::bind_method(D_METHOD("set_player_name", "v"), &CangHaiGameState::set_player_name);
	ADD_PROPERTY(PropertyInfo(Variant::STRING, "player_name"), "set_player_name", "get_player_name");

	ClassDB::bind_method(D_METHOD("get_flags"), &CangHaiGameState::get_flags);
	ADD_PROPERTY(PropertyInfo(Variant::ARRAY, "flags"), "", "get_flags");
	ClassDB::bind_method(D_METHOD("get_items"), &CangHaiGameState::get_items);
	ADD_PROPERTY(PropertyInfo(Variant::DICTIONARY, "items"), "", "get_items");
	ClassDB::bind_method(D_METHOD("get_party"), &CangHaiGameState::get_party);
	ADD_PROPERTY(PropertyInfo(Variant::ARRAY, "party"), "", "get_party");

	ClassDB::bind_method(D_METHOD("to_dict"), &CangHaiGameState::to_dict);
	ClassDB::bind_method(D_METHOD("from_dict", "data"), &CangHaiGameState::from_dict);
}

CangHaiGameState::CangHaiGameState() {}
CangHaiGameState::~CangHaiGameState() {}

void CangHaiGameState::set_flag(const String &p_flag, bool p_value) {
	int idx = flags.find(p_flag);
	if (p_value && idx == -1) {
		flags.push_back(p_flag);
	} else if (!p_value && idx != -1) {
		flags.remove_at(idx);
	}
}

bool CangHaiGameState::get_flag(const String &p_flag) const {
	return flags.has(p_flag);
}

void CangHaiGameState::add_item(const String &p_id, int64_t p_count) {
	if (p_count <= 0) {
		return;
	}
	int64_t cur = get_item_count(p_id);
	items[p_id] = cur + p_count;
}

int64_t CangHaiGameState::get_item_count(const String &p_id) const {
	if (items.has(p_id)) {
		return (int64_t)items[p_id];
	}
	return 0;
}

bool CangHaiGameState::consume_item(const String &p_id, int64_t p_count) {
	int64_t cur = get_item_count(p_id);
	if (cur < p_count) {
		return false;
	}
	int64_t left = cur - p_count;
	if (left <= 0) {
		items.erase(p_id);
	} else {
		items[p_id] = left;
	}
	return true;
}

void CangHaiGameState::add_silver(int64_t p_amount) {
	silver += p_amount;
	if (silver < 0) {
		silver = 0;
	}
}

void CangHaiGameState::add_exp(int64_t p_amount) {
	exp += p_amount;
	// 升级曲线: 升到 L(n+1) 需要 n*70 点经验。
	// Demo 里战前可获得约 135 点任务经验 + 若干野怪经验(约 60)，
	// 必须能在 BOSS 战前到达 Lv4（累积 210 点），否则单挑独眼豹必败。
	while (exp >= level * 70) {
		exp -= level * 70;
		level += 1;
		max_hp += 12;
		max_mp += 4;
		hp = max_hp;
		mp = max_mp;
	}
}

void CangHaiGameState::heal_all() {
	hp = max_hp;
	mp = max_mp;
}

Dictionary CangHaiGameState::to_dict() const {
	Dictionary d;
	d["hp"] = hp;
	d["max_hp"] = max_hp;
	d["mp"] = mp;
	d["max_mp"] = max_mp;
	d["silver"] = silver;
	d["level"] = level;
	d["exp"] = exp;
	d["player_name"] = player_name;
	d["flags"] = flags;
	d["items"] = items;
	d["party"] = party;
	return d;
}

void CangHaiGameState::from_dict(const Dictionary &p_data) {
	if (p_data.has("hp")) hp = (int64_t)p_data["hp"];
	if (p_data.has("max_hp")) max_hp = (int64_t)p_data["max_hp"];
	if (p_data.has("mp")) mp = (int64_t)p_data["mp"];
	if (p_data.has("max_mp")) max_mp = (int64_t)p_data["max_mp"];
	if (p_data.has("silver")) silver = (int64_t)p_data["silver"];
	if (p_data.has("level")) level = (int64_t)p_data["level"];
	if (p_data.has("exp")) exp = (int64_t)p_data["exp"];
	if (p_data.has("player_name")) player_name = (String)p_data["player_name"];
	if (p_data.has("flags")) flags = (Array)p_data["flags"];
	if (p_data.has("items")) items = (Dictionary)p_data["items"];
	if (p_data.has("party")) party = (Array)p_data["party"];
}

} // namespace godot
