#include "realtime_unit.h"

#include <godot_cpp/core/class_db.hpp>
#include <godot_cpp/variant/utility_functions.hpp>

namespace godot {

void CangHaiRTUnit::_bind_methods() {
	ClassDB::bind_method(D_METHOD("set_hp_safe", "v"), &CangHaiRTUnit::set_hp_safe);
	ClassDB::bind_method(D_METHOD("take_damage", "raw", "atk_element"), &CangHaiRTUnit::take_damage_el);
	ClassDB::bind_method(D_METHOD("is_actionable"), &CangHaiRTUnit::is_actionable);
	ClassDB::bind_method(D_METHOD("set_stun", "seconds"), &CangHaiRTUnit::set_stun);
	ClassDB::bind_method(D_METHOD("apply_poison", "dmg", "duration"), &CangHaiRTUnit::apply_poison);
	ClassDB::bind_method(D_METHOD("apply_buff", "stat", "value", "duration"), &CangHaiRTUnit::apply_buff);
	ClassDB::bind_method(D_METHOD("get_stat", "stat"), &CangHaiRTUnit::get_stat);
	ClassDB::bind_method(D_METHOD("tick", "delta"), &CangHaiRTUnit::tick);
	ClassDB::bind_method(D_METHOD("can_use_skill", "skill_id"), &CangHaiRTUnit::can_use_skill);
	ClassDB::bind_method(D_METHOD("get_skill_cd", "skill_id"), &CangHaiRTUnit::get_skill_cd);
	ClassDB::bind_method(D_METHOD("start_skill_cd", "skill_id", "seconds"), &CangHaiRTUnit::start_skill_cd);
	ClassDB::bind_method(D_METHOD("try_start_attack"), &CangHaiRTUnit::try_start_attack);
	ClassDB::bind_method(D_METHOD("apply_enemy_data", "data", "id"), &CangHaiRTUnit::apply_enemy_data);
	ClassDB::bind_method(D_METHOD("apply_player_data", "data"), &CangHaiRTUnit::apply_player_data);
	ClassDB::bind_method(D_METHOD("to_dict"), &CangHaiRTUnit::to_dict);

	// 字段读写（GDScript 侧统一用 get_field/set_field）
	ClassDB::bind_method(D_METHOD("get_field", "name"), &CangHaiRTUnit::get_field);
	ClassDB::bind_method(D_METHOD("set_field", "name", "value"), &CangHaiRTUnit::set_field);
}

Variant CangHaiRTUnit::get_field(const String &p_name) const {
	if (p_name == "id") return Variant(id);
	if (p_name == "display_name") return Variant(display_name);
	if (p_name == "is_enemy") return Variant(is_enemy);
	if (p_name == "alive") return Variant(alive);
	if (p_name == "hp") return Variant(hp);
	if (p_name == "max_hp") return Variant(max_hp);
	if (p_name == "mp") return Variant(mp);
	if (p_name == "max_mp") return Variant(max_mp);
	if (p_name == "atk") return Variant(atk);
	if (p_name == "def") return Variant(def);
	if (p_name == "spd") return Variant(spd);
	if (p_name == "level") return Variant(level);
	if (p_name == "position") return Variant(position);
	return Variant();
}

void CangHaiRTUnit::set_field(const String &p_name, const Variant &p_value) {
	if (p_name == "hp") { hp = (int64_t)p_value; if (hp < 0) hp = 0; if (hp > max_hp) hp = max_hp; return; }
	if (p_name == "max_hp") { max_hp = (int64_t)p_value; return; }
	if (p_name == "mp") { mp = (int64_t)p_value; return; }
	if (p_name == "max_mp") { max_mp = (int64_t)p_value; return; }
	if (p_name == "atk") { atk = (int64_t)p_value; return; }
	if (p_name == "def") { def = (int64_t)p_value; return; }
	if (p_name == "spd") { spd = (int64_t)p_value; return; }
	if (p_name == "position") { position = (Vector2)p_value; return; }
	if (p_name == "display_name") { display_name = (String)p_value; return; }
	if (p_name == "id") { id = (String)p_value; return; }
	if (p_name == "is_enemy") { is_enemy = (bool)p_value; return; }
	if (p_name == "alive") { alive = (bool)p_value; return; }
}

String CangHaiRTUnit::get_id_s() const { return id; }
String CangHaiRTUnit::get_display_name_s() const { return display_name; }
void CangHaiRTUnit::set_is_enemy(bool v) { is_enemy = v; }
bool CangHaiRTUnit::get_is_enemy() const { return is_enemy; }
bool CangHaiRTUnit::get_alive() const { return alive; }
void CangHaiRTUnit::set_hp_p(int64_t v) { hp = v; }
int64_t CangHaiRTUnit::get_hp_p() const { return hp; }
void CangHaiRTUnit::set_max_hp_p(int64_t v) { max_hp = v; }
int64_t CangHaiRTUnit::get_max_hp_p() const { return max_hp; }
void CangHaiRTUnit::set_mp_p(int64_t v) { mp = v; }
int64_t CangHaiRTUnit::get_mp_p() const { return mp; }
void CangHaiRTUnit::set_max_mp_p(int64_t v) { max_mp = v; }
int64_t CangHaiRTUnit::get_max_mp_p() const { return max_mp; }
void CangHaiRTUnit::set_atk_p(int64_t v) { atk = v; }
int64_t CangHaiRTUnit::get_atk_p() const { return atk; }
void CangHaiRTUnit::set_def_p(int64_t v) { def = v; }
int64_t CangHaiRTUnit::get_def_p() const { return def; }
void CangHaiRTUnit::set_spd_p(int64_t v) { spd = v; }
int64_t CangHaiRTUnit::get_spd_p() const { return spd; }

int64_t CangHaiRTUnit::take_damage_el(int64_t p_raw, const String &p_atk_element) {
	return take_damage(p_raw, element_from_string(p_atk_element));
}

void CangHaiRTUnit::set_hp_safe(int64_t v) {
	hp = v;
	if (hp < 0) hp = 0;
	if (hp > max_hp) hp = max_hp;
}

int64_t CangHaiRTUnit::take_damage(int64_t p_raw, Element p_atk_element) {
	if (!alive) {
		return 0;
	}
	// 无敌帧内不重复吃伤害（防止一帧多次判定叠加）
	if (hit_iframe > 0.0) {
		return 0;
	}

	double eff_def = (double)get_stat("def");
	double mult = element_multiplier(p_atk_element, element);
	// 防御按 100 + def*4 缩放，和原回合制保持同一手感
	double dmg = (double)p_raw * mult * 100.0 / (100.0 + eff_def * 4.0);

	int64_t real = (int64_t)dmg;
	if (real < 1) {
		real = 1;
	}

	hp -= real;
	if (hp <= 0) {
		hp = 0;
		alive = false;
	}
	hit_iframe = RT_HIT_IFRAME;
	return real;
}

void CangHaiRTUnit::set_stun(double p_seconds) {
	if (p_seconds > stun_t) {
		stun_t = p_seconds;
	}
}

void CangHaiRTUnit::apply_poison(int64_t p_dmg, double p_duration) {
	poison_dmg = p_dmg;
	poison_t = p_duration;
	poison_tick_acc = 0.0;
}

void CangHaiRTUnit::apply_buff(const String &p_stat, int64_t p_value, double p_duration) {
	Dictionary b;
	b["value"] = p_value;
	b["t"] = p_duration;
	buffs[p_stat] = b;
}

int64_t CangHaiRTUnit::get_stat(const String &p_stat) const {
	int64_t base = 0;
	if (p_stat == "atk") base = atk;
	else if (p_stat == "def") base = def;
	else if (p_stat == "spd") base = spd;
	else return 0;

	if (buffs.has(p_stat)) {
		Dictionary b = buffs[p_stat];
		double t = b.has("t") ? (double)b["t"] : 0.0;
		if (t > 0.0 && b.has("value")) {
			base += (int64_t)b["value"];
		}
	}
	if (base < 0) base = 0;
	return base;
}

Array CangHaiRTUnit::tick(double p_delta) {
	Array events;
	if (hit_iframe > 0.0) {
		hit_iframe -= p_delta;
		if (hit_iframe < 0.0) hit_iframe = 0.0;
	}
	if (attack_cd > 0.0) {
		attack_cd -= p_delta;
		if (attack_cd < 0.0) attack_cd = 0.0;
	}
	if (stun_t > 0.0) {
		stun_t -= p_delta;
		if (stun_t < 0.0) stun_t = 0.0;
	}

	// 招式冷却
	Array keys = skill_cd.keys();
	for (int i = 0; i < keys.size(); ++i) {
		String k = keys[i];
		double v = (double)skill_cd[k] - p_delta;
		if (v <= 0.0) {
			skill_cd.erase(k);
		} else {
			skill_cd[k] = v;
		}
	}

	// buff 倒计时
	Array bkeys = buffs.keys();
	for (int i = 0; i < bkeys.size(); ++i) {
		String k = bkeys[i];
		Dictionary b = buffs[k];
		double t = b.has("t") ? (double)b["t"] : 0.0;
		t -= p_delta;
		if (t <= 0.0) {
			buffs.erase(k);
		} else {
			b["t"] = t;
			buffs[k] = b;
		}
	}

	// 中毒：每 RT_POISON_TICK 秒掉一次血
	if (alive && poison_t > 0.0 && poison_dmg > 0) {
		poison_t -= p_delta;
		poison_tick_acc += p_delta;
		while (poison_tick_acc >= RT_POISON_TICK && alive) {
			poison_tick_acc -= RT_POISON_TICK;
			hp -= poison_dmg;
			if (hp <= 0) {
				hp = 0;
				alive = false;
				Dictionary d;
				d["kind"] = String("died");
				events.push_back(d);
			}
			Dictionary ev;
			ev["kind"] = String("poison_tick");
			ev["damage"] = poison_dmg;
			events.push_back(ev);
		}
		if (poison_t <= 0.0) {
			poison_dmg = 0;
			poison_tick_acc = 0.0;
		}
	}

	return events;
}

bool CangHaiRTUnit::can_use_skill(const String &p_skill_id) const {
	if (!alive || stun_t > 0.0) {
		return false;
	}
	return !skill_cd.has(p_skill_id);
}

double CangHaiRTUnit::get_skill_cd(const String &p_skill_id) const {
	if (!skill_cd.has(p_skill_id)) {
		return 0.0;
	}
	return (double)skill_cd[p_skill_id];
}

void CangHaiRTUnit::start_skill_cd(const String &p_skill_id, double p_seconds) {
	if (p_seconds <= 0.0) {
		return;
	}
	skill_cd[p_skill_id] = p_seconds;
}

bool CangHaiRTUnit::try_start_attack() {
	if (!alive || stun_t > 0.0 || attack_cd > 0.0) {
		return false;
	}
	attack_cd = RT_ATTACK_COOLDOWN;
	return true;
}

void CangHaiRTUnit::apply_enemy_data(const Dictionary &p_data, const String &p_id) {
	id = p_id;
	is_enemy = true;
	display_name = p_data.has("name") ? String(p_data["name"]) : p_id;
	level = p_data.has("level") ? (int64_t)p_data["level"] : 1;
	max_hp = p_data.has("hp") ? (int64_t)p_data["hp"] : 30;
	hp = max_hp;
	max_mp = p_data.has("mp") ? (int64_t)p_data["mp"] : 0;
	mp = max_mp;
	atk = p_data.has("atk") ? (int64_t)p_data["atk"] : 8;
	def = p_data.has("def") ? (int64_t)p_data["def"] : 2;
	spd = p_data.has("spd") ? (int64_t)p_data["spd"] : 100;
	element = element_from_string(p_data.has("element") ? String(p_data["element"]) : String("gang"));
	alive = true;

	skill_ids.clear();
	if (p_data.has("skills")) {
		Array sk = p_data["skills"];
		for (int i = 0; i < sk.size(); ++i) {
			skill_ids.push_back(sk[i]);
		}
	}
}

void CangHaiRTUnit::apply_player_data(const Dictionary &p_data) {
	id = String("player");
	is_enemy = false;
	display_name = p_data.has("player_name") ? String(p_data["player_name"]) : String("沈青崖");
	level = p_data.has("level") ? (int64_t)p_data["level"] : 1;
	max_hp = p_data.has("max_hp") ? (int64_t)p_data["max_hp"] : 60;
	hp = p_data.has("hp") ? (int64_t)p_data["hp"] : max_hp;
	max_mp = p_data.has("max_mp") ? (int64_t)p_data["max_mp"] : 20;
	mp = p_data.has("mp") ? (int64_t)p_data["mp"] : max_mp;
	atk = p_data.has("atk") ? (int64_t)p_data["atk"] : 12 + level * 2;
	def = p_data.has("def") ? (int64_t)p_data["def"] : 4 + level;
	spd = p_data.has("spd") ? (int64_t)p_data["spd"] : 100;
	element = ELEMENT_GANG;
	alive = true;
}

Dictionary CangHaiRTUnit::to_dict() const {
	Dictionary d;
	d["id"] = id;
	d["display_name"] = display_name;
	d["is_enemy"] = is_enemy;
	d["hp"] = hp;
	d["max_hp"] = max_hp;
	d["mp"] = mp;
	d["max_mp"] = max_mp;
	d["alive"] = alive;
	d["atk"] = atk;
	d["def"] = def;
	d["spd"] = spd;
	return d;
}

} // namespace godot
