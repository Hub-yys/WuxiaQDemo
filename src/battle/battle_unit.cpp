#include "battle_unit.h"

#include "utf8.h"

#include <godot_cpp/core/class_db.hpp>
#include <godot_cpp/variant/utility_functions.hpp>

namespace godot {

void CangHaiBattleUnit::_bind_methods() {
	// --- 构造 / 行为 ---
	ClassDB::bind_method(D_METHOD("setup_from_enemy", "data"), &CangHaiBattleUnit::setup_from_enemy);
	ClassDB::bind_method(D_METHOD("setup_from_player", "stats"), &CangHaiBattleUnit::setup_from_player);
	ClassDB::bind_method(D_METHOD("setup_raw", "id", "name", "hp", "atk", "def", "spd", "is_player"),
			&CangHaiBattleUnit::setup_raw);
	ClassDB::bind_method(D_METHOD("advance_gauge", "delta"), &CangHaiBattleUnit::advance_gauge);
	ClassDB::bind_method(D_METHOD("is_gauge_full"), &CangHaiBattleUnit::is_gauge_full);
	ClassDB::bind_method(D_METHOD("reset_gauge"), &CangHaiBattleUnit::reset_gauge);
	ClassDB::bind_method(D_METHOD("add_gauge", "amount"), &CangHaiBattleUnit::add_gauge);
	ClassDB::bind_method(D_METHOD("take_damage", "amount"), &CangHaiBattleUnit::take_damage);
	ClassDB::bind_method(D_METHOD("heal", "amount"), &CangHaiBattleUnit::heal);
	ClassDB::bind_method(D_METHOD("consume_mp", "amount"), &CangHaiBattleUnit::consume_mp);
	ClassDB::bind_method(D_METHOD("restore_mp", "amount"), &CangHaiBattleUnit::restore_mp);
	ClassDB::bind_method(D_METHOD("apply_status", "kind", "stat", "value", "turns"), &CangHaiBattleUnit::apply_status);
	ClassDB::bind_method(D_METHOD("tick_statuses"), &CangHaiBattleUnit::tick_statuses);
	ClassDB::bind_method(D_METHOD("get_dot_damage"), &CangHaiBattleUnit::get_dot_damage);
	ClassDB::bind_method(D_METHOD("is_stunned"), &CangHaiBattleUnit::is_stunned);
	ClassDB::bind_method(D_METHOD("clear_statuses"), &CangHaiBattleUnit::clear_statuses);
	ClassDB::bind_method(D_METHOD("get_skills"), &CangHaiBattleUnit::get_skills);
	ClassDB::bind_method(D_METHOD("get_sprite"), &CangHaiBattleUnit::get_sprite);
	ClassDB::bind_method(D_METHOD("get_portrait"), &CangHaiBattleUnit::get_portrait);
	ClassDB::bind_method(D_METHOD("to_dict"), &CangHaiBattleUnit::to_dict);

	// --- id ---
	ClassDB::bind_method(D_METHOD("get_unit_id"), &CangHaiBattleUnit::get_unit_id);
	ClassDB::bind_method(D_METHOD("set_unit_id", "v"), &CangHaiBattleUnit::set_unit_id);
	ADD_PROPERTY(PropertyInfo(Variant::STRING, "id"), "set_unit_id", "get_unit_id");
	ClassDB::bind_method(D_METHOD("get_id_str"), &CangHaiBattleUnit::get_id_str);

	// --- 名字 ---
	ClassDB::bind_method(D_METHOD("get_display_name"), &CangHaiBattleUnit::get_display_name);
	ClassDB::bind_method(D_METHOD("set_display_name", "v"), &CangHaiBattleUnit::set_display_name);
	ADD_PROPERTY(PropertyInfo(Variant::STRING, "display_name"), "set_display_name", "get_display_name");

	// --- 阵营 ---
	ClassDB::bind_method(D_METHOD("get_is_player_unit"), &CangHaiBattleUnit::get_is_player_unit);
	ClassDB::bind_method(D_METHOD("set_is_player_unit", "v"), &CangHaiBattleUnit::set_is_player_unit);
	ADD_PROPERTY(PropertyInfo(Variant::BOOL, "is_player"), "set_is_player_unit", "get_is_player_unit");

	// --- 存活 ---
	ClassDB::bind_method(D_METHOD("get_is_alive"), &CangHaiBattleUnit::get_is_alive);
	ClassDB::bind_method(D_METHOD("set_is_alive", "v"), &CangHaiBattleUnit::set_is_alive);
	ADD_PROPERTY(PropertyInfo(Variant::BOOL, "is_alive"), "set_is_alive", "get_is_alive");

	// --- 数值面板 ---
	ClassDB::bind_method(D_METHOD("get_hp"), &CangHaiBattleUnit::get_hp);
	ClassDB::bind_method(D_METHOD("set_hp", "v"), &CangHaiBattleUnit::set_hp);
	ADD_PROPERTY(PropertyInfo(Variant::INT, "hp"), "set_hp", "get_hp");

	ClassDB::bind_method(D_METHOD("get_max_hp"), &CangHaiBattleUnit::get_max_hp);
	ClassDB::bind_method(D_METHOD("set_max_hp", "v"), &CangHaiBattleUnit::set_max_hp);
	ADD_PROPERTY(PropertyInfo(Variant::INT, "max_hp"), "set_max_hp", "get_max_hp");

	ClassDB::bind_method(D_METHOD("get_mp"), &CangHaiBattleUnit::get_mp);
	ClassDB::bind_method(D_METHOD("set_mp", "v"), &CangHaiBattleUnit::set_mp);
	ADD_PROPERTY(PropertyInfo(Variant::INT, "mp"), "set_mp", "get_mp");

	ClassDB::bind_method(D_METHOD("get_max_mp"), &CangHaiBattleUnit::get_max_mp);
	ClassDB::bind_method(D_METHOD("set_max_mp", "v"), &CangHaiBattleUnit::set_max_mp);
	ADD_PROPERTY(PropertyInfo(Variant::INT, "max_mp"), "set_max_mp", "get_max_mp");

	ClassDB::bind_method(D_METHOD("get_atk"), &CangHaiBattleUnit::get_atk);
	ClassDB::bind_method(D_METHOD("set_atk", "v"), &CangHaiBattleUnit::set_atk);
	ADD_PROPERTY(PropertyInfo(Variant::INT, "atk"), "set_atk", "get_atk");

	ClassDB::bind_method(D_METHOD("get_def"), &CangHaiBattleUnit::get_def);
	ClassDB::bind_method(D_METHOD("set_def", "v"), &CangHaiBattleUnit::set_def);
	ADD_PROPERTY(PropertyInfo(Variant::INT, "def"), "set_def", "get_def");

	ClassDB::bind_method(D_METHOD("get_spd"), &CangHaiBattleUnit::get_spd);
	ClassDB::bind_method(D_METHOD("set_spd", "v"), &CangHaiBattleUnit::set_spd);
	ADD_PROPERTY(PropertyInfo(Variant::INT, "spd"), "set_spd", "get_spd");

	ClassDB::bind_method(D_METHOD("get_level"), &CangHaiBattleUnit::get_level);
	ClassDB::bind_method(D_METHOD("set_level", "v"), &CangHaiBattleUnit::set_level);
	ADD_PROPERTY(PropertyInfo(Variant::INT, "level"), "set_level", "get_level");

	// --- 行动条 ---
	ClassDB::bind_method(D_METHOD("get_gauge"), &CangHaiBattleUnit::get_gauge);
	ClassDB::bind_method(D_METHOD("set_gauge", "v"), &CangHaiBattleUnit::set_gauge);
	ADD_PROPERTY(PropertyInfo(Variant::FLOAT, "gauge"), "set_gauge", "get_gauge");

	// --- 元素 ---
	ClassDB::bind_method(D_METHOD("get_element_s"), &CangHaiBattleUnit::get_element_s);
	ClassDB::bind_method(D_METHOD("set_element_s", "v"), &CangHaiBattleUnit::set_element_s);
	ADD_PROPERTY(PropertyInfo(Variant::STRING, "element"), "set_element_s", "get_element_s");

	// --- 状态 / 招式 / 外观 ---
	ClassDB::bind_method(D_METHOD("get_statuses"), &CangHaiBattleUnit::get_statuses);
	ADD_PROPERTY(PropertyInfo(Variant::ARRAY, "statuses"), "", "get_statuses");

	ClassDB::bind_method(D_METHOD("get_skill_ids"), &CangHaiBattleUnit::get_skill_ids);
	ClassDB::bind_method(D_METHOD("set_skill_ids", "v"), &CangHaiBattleUnit::set_skill_ids);
	ADD_PROPERTY(PropertyInfo(Variant::ARRAY, "skill_ids"), "set_skill_ids", "get_skill_ids");

	// --- 当前选择 ---
	ClassDB::bind_method(D_METHOD("get_selected_skill"), &CangHaiBattleUnit::get_selected_skill);
	ClassDB::bind_method(D_METHOD("set_selected_skill", "v"), &CangHaiBattleUnit::set_selected_skill);
	ADD_PROPERTY(PropertyInfo(Variant::STRING, "selected_skill"), "set_selected_skill", "get_selected_skill");

	ClassDB::bind_method(D_METHOD("get_selected_target"), &CangHaiBattleUnit::get_selected_target);
	ClassDB::bind_method(D_METHOD("set_selected_target", "v"), &CangHaiBattleUnit::set_selected_target);
	ADD_PROPERTY(PropertyInfo(Variant::STRING, "selected_target"), "set_selected_target", "get_selected_target");
}

CangHaiBattleUnit::CangHaiBattleUnit() {}
CangHaiBattleUnit::~CangHaiBattleUnit() {}

void CangHaiBattleUnit::setup_from_enemy(const Dictionary &p_data) {
	id = p_data.has("id") ? String(p_data["id"]) : String("enemy");
	display_name = p_data.has("name") ? String(p_data["name"]) : id;
	is_player = false;
	alive = true;

	level = p_data.has("level") ? (int64_t)p_data["level"] : 1;
	max_hp = p_data.has("hp") ? (int64_t)p_data["hp"] : 40;
	hp = max_hp;
	max_mp = p_data.has("mp") ? (int64_t)p_data["mp"] : 0;
	mp = max_mp;
	atk = p_data.has("atk") ? (int64_t)p_data["atk"] : 8;
	def = p_data.has("def") ? (int64_t)p_data["def"] : 2;
	spd = p_data.has("spd") ? (int64_t)p_data["spd"] : 100;
	element = element_from_string(p_data.has("element") ? String(p_data["element"]) : String("gang"));

	exp_reward = p_data.has("exp") ? (int64_t)p_data["exp"] : 0;
	silver_reward = p_data.has("silver") ? (int64_t)p_data["silver"] : 0;
	drops = p_data.has("drops") ? Array(p_data["drops"]) : Array();

	skill_ids = p_data.has("skills") ? Array(p_data["skills"]) : Array();
	sprite = p_data.has("sprite") ? String(p_data["sprite"]) : String();
	portrait = p_data.has("portrait") ? String(p_data["portrait"]) : String();

	gauge = 0.0;
}

void CangHaiBattleUnit::setup_from_player(const Dictionary &p_stats) {
	id = p_stats.has("id") ? String(p_stats["id"]) : String("player");
	display_name = p_stats.has("name") ? String(p_stats["name"]) : String(u8("沈青崖"));
	is_player = true;
	alive = true;

	level = p_stats.has("level") ? (int64_t)p_stats["level"] : 1;
	max_hp = p_stats.has("max_hp") ? (int64_t)p_stats["max_hp"] : 60;
	hp = p_stats.has("hp") ? (int64_t)p_stats["hp"] : max_hp;
	max_mp = p_stats.has("max_mp") ? (int64_t)p_stats["max_mp"] : 20;
	mp = p_stats.has("mp") ? (int64_t)p_stats["mp"] : max_mp;

	// 玩家没有独立 atk/def 字段,由等级与属性推导
	atk = p_stats.has("atk") ? (int64_t)p_stats["atk"] : (8 + level * 3);
	def = p_stats.has("def") ? (int64_t)p_stats["def"] : (4 + level * 2);
	spd = p_stats.has("spd") ? (int64_t)p_stats["spd"] : (110 + level * 2);
	element = element_from_string(p_stats.has("element") ? String(p_stats["element"]) : String("xun"));

	skill_ids = p_stats.has("skills") ? Array(p_stats["skills"])
									  : Array{ String("liuyun_zhan"), String("po_feng_jue"),
												String("canglang_jianqi"), String("qinggong_shanbu"),
												String("zhi_xue_jue") };
	sprite = p_stats.has("sprite") ? String(p_stats["sprite"]) : String("res://assets/char/player_shenqingya.png");
	portrait = p_stats.has("portrait") ? String(p_stats["portrait"]) : String("res://assets/portrait/shenqingya.png");

	gauge = 0.0;
}

void CangHaiBattleUnit::setup_raw(const String &p_id, const String &p_name, int64_t p_hp, int64_t p_atk,
		int64_t p_def, int64_t p_spd, bool p_is_player) {
	id = p_id;
	display_name = p_name;
	max_hp = p_hp;
	hp = p_hp;
	max_mp = 20;
	mp = 20;
	atk = p_atk;
	def = p_def;
	spd = p_spd;
	is_player = p_is_player;
	alive = true;
	gauge = 0.0;
}

// --- 行动条 ---------------------------------------------------------------

double CangHaiBattleUnit::get_haste_mult() const {
	double mult = 1.0;
	for (int i = 0; i < statuses.size(); ++i) {
		Dictionary s = statuses[i];
		String kind = s.has("kind") ? String(s["kind"]) : String();
		if (kind == "haste") {
			mult += 0.5;
		}
	}
	return mult;
}

void CangHaiBattleUnit::advance_gauge(double p_delta) {
	if (!alive) {
		return;
	}
	double rate = (double)spd * BATTLE_SPEED_SCALE * get_haste_mult();
	gauge += rate * p_delta;
	if (gauge > BATTLE_GAUGE_MAX) {
		gauge = BATTLE_GAUGE_MAX;
	}
}

void CangHaiBattleUnit::add_gauge(double p_amount) {
	gauge += p_amount;
	if (gauge > BATTLE_GAUGE_MAX) {
		gauge = BATTLE_GAUGE_MAX;
	}
	if (gauge < 0.0) {
		gauge = 0.0;
	}
}

// --- 伤势 -----------------------------------------------------------------

int64_t CangHaiBattleUnit::take_damage(int64_t p_amount) {
	if (!alive) {
		return 0;
	}
	int64_t real = (int64_t)((double)p_amount * get_status_def_mult());
	if (real < 1 && p_amount > 0) {
		real = 1;
	}
	hp -= real;
	if (hp <= 0) {
		hp = 0;
		alive = false;
		gauge = 0.0;
	}
	return real;
}

int64_t CangHaiBattleUnit::heal(int64_t p_amount) {
	if (!alive) {
		return 0;
	}
	int64_t before = hp;
	hp += p_amount;
	if (hp > max_hp) {
		hp = max_hp;
	}
	return hp - before;
}

int64_t CangHaiBattleUnit::consume_mp(int64_t p_amount) {
	if (mp < p_amount) {
		return 0;
	}
	mp -= p_amount;
	return p_amount;
}

void CangHaiBattleUnit::restore_mp(int64_t p_amount) {
	mp += p_amount;
	if (mp > max_mp) {
		mp = max_mp;
	}
}

// --- 状态 -----------------------------------------------------------------

void CangHaiBattleUnit::apply_status(const String &p_kind, const String &p_stat, int64_t p_value, int64_t p_turns) {
	// 同名同属性状态叠加时刷新持续时间并累计层数
	for (int i = 0; i < statuses.size(); ++i) {
		Dictionary s = statuses[i];
		String k = s.has("kind") ? String(s["kind"]) : String();
		String st = s.has("stat") ? String(s["stat"]) : String();
		if (k == p_kind && st == p_stat) {
			int64_t turns = s.has("turns") ? (int64_t)s["turns"] : 0;
			int64_t val = s.has("value") ? (int64_t)s["value"] : 0;
			s["turns"] = (turns > p_turns ? turns : p_turns);
			// 毒/流血叠加伤害,增益取最大值
			if (p_kind == "poison" || p_kind == "bleed") {
				s["value"] = val + p_value;
			} else {
				s["value"] = (val > p_value ? val : p_value);
			}
			statuses[i] = s;
			return;
		}
	}
	Dictionary s;
	s["kind"] = p_kind;
	s["stat"] = p_stat;
	s["value"] = p_value;
	s["turns"] = p_turns;
	statuses.push_back(s);
}

Array CangHaiBattleUnit::get_dot_damage() {
	int64_t poison = 0;
	int64_t bleed = 0;
	for (int i = 0; i < statuses.size(); ++i) {
		Dictionary s = statuses[i];
		String kind = s.has("kind") ? String(s["kind"]) : String();
		int64_t val = s.has("value") ? (int64_t)s["value"] : 0;
		if (kind == "poison") {
			poison += val;
		} else if (kind == "bleed") {
			bleed += val;
		}
	}
	Array out;
	out.push_back(poison);
	out.push_back(bleed);
	return out;
}

void CangHaiBattleUnit::tick_statuses() {
	for (int i = statuses.size() - 1; i >= 0; --i) {
		Dictionary s = statuses[i];
		int64_t turns = s.has("turns") ? (int64_t)s["turns"] : 0;
		turns -= 1;
		if (turns <= 0) {
			statuses.remove_at(i);
		} else {
			s["turns"] = turns;
			statuses[i] = s;
		}
	}
}

bool CangHaiBattleUnit::is_stunned() const {
	for (int i = 0; i < statuses.size(); ++i) {
		Dictionary s = statuses[i];
		if (String(s.get("kind", String())) == "stun") {
			return true;
		}
	}
	return false;
}

void CangHaiBattleUnit::clear_statuses() {
	statuses.clear();
}

double CangHaiBattleUnit::get_status_atk_mult() const {
	double mult = 1.0;
	for (int i = 0; i < statuses.size(); ++i) {
		Dictionary s = statuses[i];
		String stat = s.has("stat") ? String(s["stat"]) : String();
		int64_t val = s.has("value") ? (int64_t)s["value"] : 0;
		if (stat == "atk") {
			mult += (double)val / 100.0;
		}
	}
	if (mult < 0.2) {
		mult = 0.2;
	}
	return mult;
}

double CangHaiBattleUnit::get_status_def_mult() const {
	double mult = 1.0;
	for (int i = 0; i < statuses.size(); ++i) {
		Dictionary s = statuses[i];
		String stat = s.has("stat") ? String(s["stat"]) : String();
		int64_t val = s.has("value") ? (int64_t)s["value"] : 0;
		String kind = s.has("kind") ? String(s["kind"]) : String();
		if (stat == "def") {
			// 护体/增益以减伤形式生效:def +30 -> 减伤 30%
			mult *= (1.0 - (double)val / 100.0);
		}
		if (kind == "guard") {
			mult *= (1.0 - (double)val / 100.0);
		}
	}
	if (mult < 0.1) {
		mult = 0.1;
	}
	if (mult > 3.0) {
		mult = 3.0;
	}
	return mult;
}

Dictionary CangHaiBattleUnit::to_dict() const {
	Dictionary d;
	d["id"] = id;
	d["display_name"] = display_name;
	d["is_player"] = is_player;
	d["is_alive"] = alive;
	d["hp"] = hp;
	d["max_hp"] = max_hp;
	d["mp"] = mp;
	d["max_mp"] = max_mp;
	d["atk"] = atk;
	d["def"] = def;
	d["spd"] = spd;
	d["level"] = level;
	d["element"] = element_to_string(element);
	d["gauge"] = gauge;
	d["statuses"] = statuses;
	d["skills"] = skill_ids;
	d["sprite"] = sprite;
	d["portrait"] = portrait;
	return d;
}

} // namespace godot
