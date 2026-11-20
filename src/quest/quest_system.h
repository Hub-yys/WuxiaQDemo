#ifndef CANGHAI_QUEST_SYSTEM_H
#define CANGHAI_QUEST_SYSTEM_H

#include <godot_cpp/classes/node.hpp>
#include <godot_cpp/classes/ref_counted.hpp>
#include <godot_cpp/variant/array.hpp>
#include <godot_cpp/variant/dictionary.hpp>
#include <godot_cpp/variant/string.hpp>

#include "game_database.h"
#include "game_state.h"

namespace godot {

// 单个任务运行时状态
struct QuestProgress {
	String id;
	String state; // inactive / active / ready / completed
	Array counts; // 与 objectives 一一对应的当前计数
	bool goal_met = false;
};

// 任务系统:接取、上报事件、判定目标、发奖励
class CangHaiQuestSystem : public Node {
	GDCLASS(CangHaiQuestSystem, Node)

	Ref<CangHaiDatabase> db;
	CangHaiGameState *state = nullptr; // Node 不能用 Ref<>
	Dictionary progress;               // quest_id -> Dictionary(见 QuestProgress)
	String last_message;

protected:
	static void _bind_methods();

	void _refresh_quest(const String &p_quest_id);
	bool _check_ready(const String &p_quest_id, const Dictionary &p_quest, Dictionary &r_prog);

public:
	CangHaiQuestSystem();
	~CangHaiQuestSystem();

	void setup(const Ref<CangHaiDatabase> &p_db, CangHaiGameState *p_state);
	bool is_ready_to_use() const { return db.is_valid() && state != nullptr; }

	void accept_quest(const String &p_quest_id);
	void complete_quest(const String &p_quest_id);
	String get_quest_state(const String &p_quest_id) const;

	void report_event(const String &p_kind, const String &p_target, int64_t p_count = 1);
	Array get_active_quests() const;
	Array get_completed_quest_ids() const;
	String get_last_message() const { return last_message; }

	Array get_quest_objectives(const String &p_quest_id) const;
	Dictionary to_dict() const;
	void from_dict(const Dictionary &p_data);
};

} // namespace godot

#endif // CANGHAI_QUEST_SYSTEM_H
