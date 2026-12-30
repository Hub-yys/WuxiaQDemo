#ifndef CANGHAI_REALTIME_SYSTEM_H
#define CANGHAI_REALTIME_SYSTEM_H

#include <godot_cpp/classes/node.hpp>
#include <godot_cpp/classes/ref.hpp>
#include <godot_cpp/variant/array.hpp>
#include <godot_cpp/variant/dictionary.hpp>
#include <godot_cpp/variant/string.hpp>
#include <godot_cpp/variant/vector2.hpp>

#include "realtime_types.h"
#include "realtime_unit.h"

namespace godot {

class CangHaiDatabase;
class CangHaiGameState;

// 实时战斗系统（大世界原地开打）。
//
// 设计要点：
//   - 没有行动条、没有"回合"。所有计时都是秒，由 GDScript 每帧 tick(delta) 推进。
//   - 位置是真世界坐标，命中判定用圆形距离：近战 RT_MELEE_RANGE，内功 RT_RANGE_RANGE。
//   - 伤害/克制/状态沿用原回合制的公式与五行表，保证数值手感一致。
//   - 敌人 AI：追最近目标 -> 进入攻击距离 -> 按冷却出招。
class CangHaiRTSystem : public Node {
	GDCLASS(CangHaiRTSystem, Node)

public:
	Ref<CangHaiDatabase> db;
	CangHaiGameState *state = nullptr; // Node 不能用 Ref<>

	Ref<CangHaiRTUnit> player;
	Array enemies;   // Ref<CangHaiRTUnit>
	Array allies;    // 预留：队友

	double battle_time = 0.0;
	bool finished = false;
	bool victory = false;

	// 统计：击杀掉的敌人 id（供掉落/经验结算）
	Array killed_ids;
	int64_t exp_gained = 0;
	int64_t silver_gained = 0;

protected:
	static void _bind_methods();

public:
	CangHaiRTSystem() {}
	~CangHaiRTSystem() {}

	void setup(const Ref<CangHaiDatabase> &p_db, CangHaiGameState *p_state);

	// 开战：用 enemy_ids 生成敌人；玩家数据取自 GameState
	void begin(const Array &p_enemy_ids, const Vector2 &p_player_pos);
	void clear();

	// 每帧推进。返回本帧事件数组（供 GDScript 播放特效/飘字）
	//   {"kind":"damage","target":"id","amount":N,"element":"gang","crit":bool}
	//   {"kind":"heal",...} {"kind":"died","target":"id"} {"kind":"skill","actor":"id","skill":"id","hits":[...]}
	//   {"kind":"victory"} / {"kind":"defeat"}
	Array tick(double p_delta, const Dictionary &p_positions);

	// 玩家出招。skill_id 为空 -> 普攻。
	// 返回事件数组；无法出招时返回空数组并在 last_error 里说明原因。
	Array player_cast(const String &p_skill_id, const Vector2 &p_aim_dir);

	// 敌人 AI 出招（由 tick 内部调用，这里暴露供测试）
	Array enemy_act(const Ref<CangHaiRTUnit> &p_unit);

	Ref<CangHaiRTUnit> find_unit(const String &p_id) const;
	Array get_enemies() const { return enemies; }
	Ref<CangHaiRTUnit> get_player() const { return player; }
	bool is_finished() const { return finished; }
	bool is_victory() const { return victory; }
	String get_last_error() const { return last_error; }

	// 结算：把经验/银两写回 GameState，返回掉落物品数组
	Array settle();

private:
	String last_error;

	// 计算一次命中：raw_atk 已含招式倍率
	int64_t _deal(const Ref<CangHaiRTUnit> &p_target, int64_t p_raw, Element p_element,
			Array &r_events, const String &p_source_id);

	// 以 origin 为圆心、radius 为半径，找敌方单位
	Array _units_in_radius(const Vector2 &p_origin, double p_radius, bool p_want_enemy) const;

	// 应用招式的附加效果（毒/晕/buff/heal）
	void _apply_skill_effects(const Dictionary &p_skill, const Ref<CangHaiRTUnit> &p_actor,
			const Ref<CangHaiRTUnit> &p_target, Array &r_events);

	bool _check_finished();
};

} // namespace godot

#endif // CANGHAI_REALTIME_SYSTEM_H
