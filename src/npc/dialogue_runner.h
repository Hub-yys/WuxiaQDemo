#ifndef CANGHAI_DIALOGUE_RUNNER_H
#define CANGHAI_DIALOGUE_RUNNER_H

#include <godot_cpp/classes/node.hpp>
#include <godot_cpp/variant/array.hpp>
#include <godot_cpp/variant/dictionary.hpp>
#include <godot_cpp/variant/string.hpp>

#include "game_database.h"

namespace godot {

// 对话推进器:逐行推进、分支跳转、动作派发(通过信号交给 Godot 侧执行)
class CangHaiDialogueRunner : public Node {
	GDCLASS(CangHaiDialogueRunner, Node)

	Ref<CangHaiDatabase> db;

	String current_id;      // 当前对话段 id
	Array lines;            // 当前段的行
	int64_t index = 0;      // 当前行下标
	bool finished = true;
	bool waiting_choice = false;
	String pending_next;    // 段结束后跳转目标
	Array pending_actions;  // 待取走的动作队列

	Dictionary _make_current() const;
	void _emit_actions_for_line(const Dictionary &p_line);
	void _finish_or_next();

protected:
	static void _bind_methods();

public:
	CangHaiDialogueRunner();
	~CangHaiDialogueRunner();

	void setup(const Ref<CangHaiDatabase> &p_db);
	void load_dialogue(const String &p_dialogue_id);
	void advance();
	void choose(int64_t p_index);
	bool is_finished() const { return finished; }
	bool is_waiting_choice() const { return waiting_choice; }
	Dictionary get_current() const;
	String get_current_dialogue_id() const { return current_id; }
	// 一次性取出并清空本帧累积的动作（供 GDScript 轮询，也可用信号）
	Array take_pending_actions();
};

} // namespace godot

#endif // CANGHAI_DIALOGUE_RUNNER_H
