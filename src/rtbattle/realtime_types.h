#ifndef CANGHAI_REALTIME_TYPES_H
#define CANGHAI_REALTIME_TYPES_H

#include <godot_cpp/variant/string.hpp>

namespace godot {

// 五行属性:刚 / 柔 / 迅
enum Element {
	ELEMENT_GANG = 0, // 刚
	ELEMENT_ROU = 1,  // 柔
	ELEMENT_XUN = 2,  // 迅
};

// 招式类型
enum SkillType {
	SKILL_EXTERNAL = 0, // 外功(近身，范围小)
	SKILL_INTERNAL = 1, // 内功(耗内力，范围大/远程)
	SKILL_LIGHT = 2,    // 轻功(位移/增益)
};

// 目标类型
enum TargetType {
	TARGET_SINGLE = 0,  // 单体
	TARGET_ALL_ENEMY = 1, // 范围(实时的"一圈内全部")
	TARGET_SELF = 2,    // 自身
	TARGET_ALLY = 3,    // 队友
};

// 状态类型（实时版：用秒数而不是"回合"）
enum StatusKind {
	STATUS_POISON = 0, // 中毒，每 0.5 秒掉一次血
	STATUS_STUN = 1,   // 眩晕，不能行动
	STATUS_GUARD = 2,  // 护体，减伤
	STATUS_BUFF = 3,   // 属性增益
	STATUS_DEBUFF = 4, // 属性减益
};

inline Element element_from_string(const String &p_s) {
	if (p_s == "gang") return ELEMENT_GANG;
	if (p_s == "rou") return ELEMENT_ROU;
	if (p_s == "xun") return ELEMENT_XUN;
	return ELEMENT_GANG;
}

inline String element_to_string(Element p_e) {
	switch (p_e) {
		case ELEMENT_ROU: return String("rou");
		case ELEMENT_XUN: return String("xun");
		default: return String("gang");
	}
}

inline SkillType skill_type_from_string(const String &p_s) {
	if (p_s == "internal") return SKILL_INTERNAL;
	if (p_s == "light") return SKILL_LIGHT;
	return SKILL_EXTERNAL;
}

inline TargetType target_from_string(const String &p_s) {
	if (p_s == "all_enemy") return TARGET_ALL_ENEMY;
	if (p_s == "self") return TARGET_SELF;
	if (p_s == "ally") return TARGET_ALLY;
	return TARGET_SINGLE;
}

// 属性克制: 刚克迅 / 迅克柔 / 柔克刚
// 克制方 x1.3，被克 x0.8，同属性 x1.0
inline double element_multiplier(Element p_atk, Element p_def) {
	if (p_atk == p_def) {
		return 1.0;
	}
	bool counters = false;
	if (p_atk == ELEMENT_GANG && p_def == ELEMENT_XUN) counters = true;
	else if (p_atk == ELEMENT_XUN && p_def == ELEMENT_ROU) counters = true;
	else if (p_atk == ELEMENT_ROU && p_def == ELEMENT_GANG) counters = true;

	return counters ? 1.3 : 0.8;
}

// ---------------------------------------------------------------------
//  实时战斗参数（秒 / 像素）
// ---------------------------------------------------------------------
// 普攻间隔（秒）
constexpr double RT_ATTACK_COOLDOWN = 0.45;
// 招式冷却基数（秒），实际按招式 power 缩放
constexpr double RT_SKILL_COOLDOWN_BASE = 0.9;
// 近身判定半径（像素）—— 外功
constexpr double RT_MELEE_RANGE = 92.0;
// 内功范围（像素）
constexpr double RT_RANGE_RANGE = 168.0;
// 受击无敌帧（秒），防止一帧内被多个判定重复扣血
constexpr double RT_HIT_IFRAME = 0.12;
// 中毒每跳间隔（秒）
constexpr double RT_POISON_TICK = 0.5;

} // namespace godot

#endif // CANGHAI_REALTIME_TYPES_H
