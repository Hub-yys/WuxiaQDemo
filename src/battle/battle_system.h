#ifndef CANGHAI_BATTLE_SYSTEM_H
#define CANGHAI_BATTLE_SYSTEM_H

#include <godot_cpp/classes/node.hpp>
#include <godot_cpp/templates/vector.hpp>
#include <godot_cpp/variant/array.hpp>
#include <godot_cpp/variant/dictionary.hpp>
#include <godot_cpp/variant/string.hpp>

#include "battle_types.h"
#include "battle_unit.h"
#include "game_database.h"
#include "game_state.h"

namespace godot {

// 战斗阶段
enum BattlePhase {
	PHASE_IDLE = 0,       // 未开始
	PHASE_RUNNING = 1,    // 行动条推进中
	PHASE_WAIT_INPUT = 2, // 等待玩家选招
	PHASE_EXECUTING = 3,  // 招式中(分帧播放)
	PHASE_FINISHED = 4,
};

// 半即时 ATB 战斗系统
class CangHaiBattleSystem : public Node {
	GDCLASS(CangHaiBattleSystem, Node)

	Ref<CangHaiDatabase> db;
	CangHaiGameState *gs = nullptr; // Node 不能用 Ref<>,GameState 由 Game autoload 持有

	Vector<Ref<CangHaiBattleUnit>> allies;
	Vector<Ref<CangHaiBattleUnit>> enemies;
	Array battle_log;

	BattlePhase phase = PHASE_IDLE;
	bool victory = false;
	bool finished = false;
	int64_t turn_count = 0;

	Ref<CangHaiBattleUnit> actor;
	String pending_skill;
	String pending_target;
	bool auto_apply_result = true;

	// 分帧执行:先让 UI 播动作,再真正结算
	double exec_timer = 0.0;

	Dictionary _ai_choose(const Ref<CangHaiBattleUnit> &p_unit);
	int64_t _resolve_skill(const Ref<CangHaiBattleUnit> &p_actor, const Dictionary &p_skill,
			const Ref<CangHaiBattleUnit> &p_target);
	void _apply_effects(const Ref<CangHaiBattleUnit> &p_actor, const Dictionary &p_skill,
			const Ref<CangHaiBattleUnit> &p_target);
	void _log(const String &p_text);
	Ref<CangHaiBattleUnit> _find_unit(const String &p_id) const;
	void _check_end();
	void _begin_turn_for(const Ref<CangHaiBattleUnit> &p_unit);
	Array _valid_targets_for(const Ref<CangHaiBattleUnit> &p_unit, const Dictionary &p_skill) const;
	void _do_enemy_turn();
	Ref<CangHaiBattleUnit> _pick_enemy_target(const Ref<CangHaiBattleUnit> &p_unit) const;

protected:
	static void _bind_methods();

public:
	CangHaiBattleSystem();
	~CangHaiBattleSystem();

	void setup(const Array &p_party_ids, const Array &p_enemy_ids,
			const Ref<CangHaiDatabase> &p_db, CangHaiGameState *p_gs);
	void start();
	void tick(double p_delta);

	bool is_waiting_player_input() const { return phase == PHASE_WAIT_INPUT; }
	bool is_finished() const { return finished; }

	Ref<CangHaiBattleUnit> get_actor() const { return actor; }
	Array get_ready_units() const;
	Array get_allies() const;
	Array get_enemies() const;
	Array get_battle_log() const { return battle_log; }
	Dictionary get_result() const;
	String get_phase() const;

	// 玩家输入
	void select_skill(const String &p_skill_id);
	void select_target(const String &p_unit_id);
	void confirm_action();
	void cancel_action();

	// 便利查询(供 GDScript UI)
	Array get_actor_skills() const;
	Array get_valid_targets() const;
	int64_t get_turn_count() const { return turn_count; }
	String get_pending_skill() const { return pending_skill; }
	String get_pending_target() const { return pending_target; }
	Dictionary get_skill_info(const String &p_skill_id) const;
	bool try_flee();

	void set_auto_apply_result(bool p_v) { auto_apply_result = p_v; }
	bool get_auto_apply_result() const { return auto_apply_result; }
};

} // namespace godot

#endif // CANGHAI_BATTLE_SYSTEM_H
