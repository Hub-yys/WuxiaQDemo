#ifndef CANGHAI_REALTIME_UNIT_H
#define CANGHAI_REALTIME_UNIT_H

#include <godot_cpp/classes/ref.hpp>
#include <godot_cpp/classes/ref_counted.hpp>
#include <godot_cpp/variant/array.hpp>
#include <godot_cpp/variant/dictionary.hpp>
#include <godot_cpp/variant/string.hpp>
#include <godot_cpp/variant/vector2.hpp>

#include "realtime_types.h"

namespace godot {

// 实时战斗单位。与原地回合制不同：这里没有行动条，
// 位置、冷却、无敌帧都是"秒"与"像素"驱动的。
class CangHaiRTUnit : public RefCounted {
	GDCLASS(CangHaiRTUnit, RefCounted)

public:
	String id;
	String display_name;
	bool is_enemy = false;

	int64_t level = 1;
	int64_t hp = 60;
	int64_t max_hp = 60;
	int64_t mp = 20;
	int64_t max_mp = 20;
	int64_t atk = 10;
	int64_t def = 3;
	int64_t spd = 100;
	Element element = ELEMENT_GANG;

	// 世界坐标（由 GDScript 每帧同步进来）
	Vector2 position;
	// 朝向单位向量
	Vector2 facing = Vector2(0, 1);

	bool alive = true;

	// --- 实时计时 ---
	double attack_cd = 0.0;   // 普攻冷却剩余
	double hit_iframe = 0.0;  // 受击无敌帧剩余
	double stun_t = 0.0;      // 眩晕剩余
	Dictionary skill_cd;      // skill_id -> 剩余冷却

	// --- 增益/减益 ---
	Dictionary buffs;  // stat -> {"value": int, "t": 剩余秒}

	// --- 中毒 ---
	int64_t poison_dmg = 0;
	double poison_t = 0.0;
	double poison_tick_acc = 0.0;

	Array skill_ids;

protected:
	static void _bind_methods();

public:
	CangHaiRTUnit() {}
	~CangHaiRTUnit() {}

	// --- 基础 ---
	void set_hp_safe(int64_t v);
	int64_t take_damage(int64_t raw, Element atk_element);
	int64_t take_damage_el(int64_t raw, const String &p_atk_element);
	bool is_actionable() const { return alive && stun_t <= 0.0; }

	void set_stun(double seconds);
	void apply_poison(int64_t dmg_per_tick, double duration);
	void apply_buff(const String &stat, int64_t value, double duration);
	int64_t get_stat(const String &stat) const; // atk/def/spd 含 buff

	// --- 每帧推进（GDScript 每帧调用）---
	// 返回本帧发生的事件数组，每项是 Dictionary：
	//   {"kind":"poison_tick","damage":N} / {"kind":"died"}
	Array tick(double delta);

	// --- 冷却 ---
	bool can_use_skill(const String &skill_id) const;
	double get_skill_cd(const String &skill_id) const;
	void start_skill_cd(const String &skill_id, double seconds);
	bool try_start_attack();

	// 把数据表里的敌人定义套到本单位上
	void apply_enemy_data(const Dictionary &p_data, const String &p_id);
	void apply_player_data(const Dictionary &p_data);

	Dictionary to_dict() const;

	// --- 通用字段访问（GDScript 用）---
	Variant get_field(const String &p_name) const;
	void set_field(const String &p_name, const Variant &p_value);

	// --- 属性访问器（供 ClassDB 绑定）---
	String get_id_s() const;
	String get_display_name_s() const;
	void set_is_enemy(bool v);
	bool get_is_enemy() const;
	bool get_alive() const;
	void set_hp_p(int64_t v); int64_t get_hp_p() const;
	void set_max_hp_p(int64_t v); int64_t get_max_hp_p() const;
	void set_mp_p(int64_t v); int64_t get_mp_p() const;
	void set_max_mp_p(int64_t v); int64_t get_max_mp_p() const;
	void set_atk_p(int64_t v); int64_t get_atk_p() const;
	void set_def_p(int64_t v); int64_t get_def_p() const;
	void set_spd_p(int64_t v); int64_t get_spd_p() const;
};

} // namespace godot

#endif // CANGHAI_REALTIME_UNIT_H
