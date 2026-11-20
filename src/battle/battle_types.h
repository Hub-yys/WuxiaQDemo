#ifndef CANGHAI_BATTLE_TYPES_H
#define CANGHAI_BATTLE_TYPES_H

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
	SKILL_EXTERNAL = 0, // 外功(吃臂力,不耗内力)
	SKILL_INTERNAL = 1, // 内功(吃根骨,耗内力)
	SKILL_LIGHT = 2,    // 轻功(身法,回复行动条)
};

// 目标类型
enum TargetType {
	TARGET_SINGLE = 0,
	TARGET_ALL_ENEMY = 1,
	TARGET_SELF = 2,
	TARGET_ALLY = 3,
};

// 状态类型
enum StatusKind {
	STATUS_POISON = 0, // 中毒,每回合掉血
	STATUS_BLEED = 1,  // 流血,行动时掉血
	STATUS_GUARD = 2,  // 护体,减伤
	STATUS_HASTE = 3,  // 加速,行动条加快
	STATUS_STUN = 4,   // 眩晕,跳过出手
	STATUS_BUFF = 5,   // 通用属性增益
	STATUS_DEBUFF = 6, // 通用属性减益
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

inline StatusKind status_from_string(const String &p_s) {
	if (p_s == "poison") return STATUS_POISON;
	if (p_s == "bleed") return STATUS_BLEED;
	if (p_s == "guard") return STATUS_GUARD;
	if (p_s == "haste") return STATUS_HASTE;
	if (p_s == "stun") return STATUS_STUN;
	if (p_s == "buff") return STATUS_BUFF;
	return STATUS_DEBUFF;
}

// 属性克制: 刚克迅 / 迅克柔 / 柔克刚
// 克制方 x1.3,被克 x0.8,同属性 x1.0
inline float element_multiplier(Element p_atk, Element p_def) {
	if (p_atk == p_def) {
		return 1.0f;
	}
	// 克制关系表:atk 克 def
	bool counters = false;
	if (p_atk == ELEMENT_GANG && p_def == ELEMENT_XUN) counters = true;
	else if (p_atk == ELEMENT_XUN && p_def == ELEMENT_ROU) counters = true;
	else if (p_atk == ELEMENT_ROU && p_def == ELEMENT_GANG) counters = true;

	if (counters) {
		return 1.3f;
	}
	return 0.8f;
}

// 行动条上限
constexpr double BATTLE_GAUGE_MAX = 1000.0;
// 行动条增长速度系数(调参控制战斗节奏)
constexpr double BATTLE_SPEED_SCALE = 3.2;

} // namespace godot

#endif // CANGHAI_BATTLE_TYPES_H
