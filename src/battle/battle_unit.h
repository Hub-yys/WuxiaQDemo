#ifndef CANGHAI_BATTLE_UNIT_H
#define CANGHAI_BATTLE_UNIT_H

#include <godot_cpp/classes/ref_counted.hpp>
#include <godot_cpp/variant/array.hpp>
#include <godot_cpp/variant/dictionary.hpp>
#include <godot_cpp/variant/string.hpp>

#include "battle_types.h"

namespace godot {

// 战斗中的单个单位(我方角色或敌人)
class CangHaiBattleUnit : public RefCounted {
	GDCLASS(CangHaiBattleUnit, RefCounted)

public:
	String id;
	String display_name;
	bool is_player = false;
	bool alive = true;

	int64_t hp = 1;
	int64_t max_hp = 1;
	int64_t mp = 0;
	int64_t max_mp = 0;
	int64_t atk = 1;
	int64_t def = 0;
	int64_t spd = 100;
	int64_t level = 1;

	Element element = ELEMENT_GANG;
	double gauge = 0.0;

	Array skill_ids;      // 可用招式 id
	Array statuses;       // [{kind,stat,value,turns,status}]
	String sprite;        // 贴图路径
	String portrait;      // 立绘路径

	// 记录敌方掉落/经验(仅敌人用)
	int64_t exp_reward = 0;
	int64_t silver_reward = 0;
	Array drops;

	// 本回合玩家已选的招式与目标
	String selected_skill;
	String selected_target;

protected:
	static void _bind_methods();

public:
	CangHaiBattleUnit();
	~CangHaiBattleUnit();

	// --- 构造 ---
	void setup_from_enemy(const Dictionary &p_data);
	void setup_from_player(const Dictionary &p_stats);
	void setup_raw(const String &p_id, const String &p_name, int64_t p_hp, int64_t p_atk,
			int64_t p_def, int64_t p_spd, bool p_is_player);

	// --- 行动条 ---
	void advance_gauge(double p_delta);
	bool is_gauge_full() const { return gauge >= BATTLE_GAUGE_MAX; }
	void reset_gauge() { gauge = 0.0; }
	void add_gauge(double p_amount);
	double get_haste_mult() const;

	// --- 伤势 ---
	int64_t take_damage(int64_t p_amount);
	int64_t heal(int64_t p_amount);
	int64_t consume_mp(int64_t p_amount);
	void restore_mp(int64_t p_amount);

	// --- 状态 ---
	void apply_status(const String &p_kind, const String &p_stat, int64_t p_value, int64_t p_turns);
	void tick_statuses();            // 回合结束:扣持续时间、结算毒/流血
	Array get_dot_damage();          // 返回本回合持续伤害 {poison, bleed}
	bool is_stunned() const;
	void clear_statuses();
	double get_status_atk_mult() const;
	double get_status_def_mult() const;

	Array get_skills() const { return skill_ids; }
	String get_sprite() const { return sprite; }
	String get_portrait() const { return portrait; }

	// --- 属性访问器(供 GDScript) ---
	void set_unit_id(const String &p_v) { id = p_v; }
	String get_unit_id() const { return id; }
	void set_display_name(const String &p_v) { display_name = p_v; }
	String get_display_name() const { return display_name; }
	void set_is_player_unit(bool p_v) { is_player = p_v; }
	bool get_is_player_unit() const { return is_player; }
	bool get_is_alive() const { return alive; }
	void set_is_alive(bool p_v) { alive = p_v; }

	void set_hp(int64_t p_v) { hp = p_v; }
	int64_t get_hp() const { return hp; }
	void set_max_hp(int64_t p_v) { max_hp = p_v; }
	int64_t get_max_hp() const { return max_hp; }
	void set_mp(int64_t p_v) { mp = p_v; }
	int64_t get_mp() const { return mp; }
	void set_max_mp(int64_t p_v) { max_mp = p_v; }
	int64_t get_max_mp() const { return max_mp; }
	void set_atk(int64_t p_v) { atk = p_v; }
	int64_t get_atk() const { return atk; }
	void set_def(int64_t p_v) { def = p_v; }
	int64_t get_def() const { return def; }
	void set_spd(int64_t p_v) { spd = p_v; }
	int64_t get_spd() const { return spd; }
	void set_gauge(double p_v) { gauge = p_v; }
	double get_gauge() const { return gauge; }
	void set_element_s(const String &p_v) { element = element_from_string(p_v); }
	String get_element_s() const { return element_to_string(element); }
	Array get_statuses() const { return statuses; }
	void set_selected_skill(const String &p_v) { selected_skill = p_v; }
	String get_selected_skill() const { return selected_skill; }
	void set_selected_target(const String &p_v) { selected_target = p_v; }
	String get_selected_target() const { return selected_target; }
	int64_t get_level() const { return level; }
	void set_level(int64_t p_v) { level = p_v; }

	void set_skill_ids(const Array &p_v) { skill_ids = p_v; }
	Array get_skill_ids() const { return skill_ids; }
	String get_id_str() const { return id; }
	Dictionary to_dict() const;
};

} // namespace godot

#endif // CANGHAI_BATTLE_UNIT_H
