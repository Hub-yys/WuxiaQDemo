#include "dialogue_runner.h"

#include "utf8.h"

#include <godot_cpp/core/class_db.hpp>
#include <godot_cpp/variant/utility_functions.hpp>

namespace godot {

void CangHaiDialogueRunner::_bind_methods() {
	ClassDB::bind_method(D_METHOD("setup", "db"), &CangHaiDialogueRunner::setup);
	ClassDB::bind_method(D_METHOD("load_dialogue", "dialogue_id"), &CangHaiDialogueRunner::load_dialogue);
	ClassDB::bind_method(D_METHOD("advance"), &CangHaiDialogueRunner::advance);
	ClassDB::bind_method(D_METHOD("choose", "index"), &CangHaiDialogueRunner::choose);
	ClassDB::bind_method(D_METHOD("is_finished"), &CangHaiDialogueRunner::is_finished);
	ClassDB::bind_method(D_METHOD("is_waiting_choice"), &CangHaiDialogueRunner::is_waiting_choice);
	ClassDB::bind_method(D_METHOD("get_current"), &CangHaiDialogueRunner::get_current);
	ClassDB::bind_method(D_METHOD("get_current_dialogue_id"), &CangHaiDialogueRunner::get_current_dialogue_id);
	ClassDB::bind_method(D_METHOD("take_pending_actions"), &CangHaiDialogueRunner::take_pending_actions);

	ADD_SIGNAL(MethodInfo("dialogue_started", PropertyInfo(Variant::STRING, "dialogue_id")));
	ADD_SIGNAL(MethodInfo("line_shown", PropertyInfo(Variant::DICTIONARY, "line")));
	ADD_SIGNAL(MethodInfo("action_triggered", PropertyInfo(Variant::STRING, "action")));
	ADD_SIGNAL(MethodInfo("choices_shown", PropertyInfo(Variant::ARRAY, "choices")));
	ADD_SIGNAL(MethodInfo("dialogue_finished", PropertyInfo(Variant::STRING, "dialogue_id")));
}

CangHaiDialogueRunner::CangHaiDialogueRunner() {}
CangHaiDialogueRunner::~CangHaiDialogueRunner() {}

void CangHaiDialogueRunner::setup(const Ref<CangHaiDatabase> &p_db) {
	db = p_db;
}

void CangHaiDialogueRunner::load_dialogue(const String &p_dialogue_id) {
	lines.clear();
	index = 0;
	finished = false;
	waiting_choice = false;
	pending_next = String();
	current_id = p_dialogue_id;

	if (db.is_null()) {
		UtilityFunctions::printerr(u8("[Dialogue] Database 未设置"));
		finished = true;
		return;
	}

	Dictionary d = db->get_dialogue(p_dialogue_id);
	if (d.is_empty()) {
		UtilityFunctions::printerr(u8("[Dialogue] 找不到对话: "), p_dialogue_id);
		finished = true;
		return;
	}

	lines = d.has("lines") ? Array(d["lines"]) : Array();
	pending_next = d.has("next") ? String(d["next"]) : String();

	if (lines.size() == 0) {
		_finish_or_next();
		return;
	}

	emit_signal("dialogue_started", p_dialogue_id);
	_emit_actions_for_line(Dictionary(lines[0]));
	emit_signal("line_shown", get_current());
}

Dictionary CangHaiDialogueRunner::_make_current() const {
	Dictionary out;
	out["speaker"] = String();
	out["text"] = String();
	out["portrait"] = String();
	out["choices"] = Array();
	out["kind"] = String("line");

	if (index < 0 || index >= lines.size()) {
		out["kind"] = String("end");
		return out;
	}

	Dictionary line = lines[index];

	if (line.has("choice")) {
		out["kind"] = String("choice");
		Array raw = line["choice"];
		Array choices;
		for (int i = 0; i < raw.size(); ++i) {
			Dictionary c = raw[i];
			Dictionary e;
			e["index"] = i;
			e["text"] = c.get("text", String(u8("……")));
			e["next"] = c.get("next", String());
			choices.push_back(e);
		}
		out["choices"] = choices;
		// 选项也可以带说话人（可选）
		out["speaker"] = line.get("speaker", String());
		out["text"] = line.get("text", String());
		return out;
	}

	out["speaker"] = line.get("speaker", String());
	out["text"] = line.get("text", String());
	if (line.has("portrait")) {
		out["portrait"] = line["portrait"];
	}
	return out;
}

void CangHaiDialogueRunner::_emit_actions_for_line(const Dictionary &p_line) {
	if (!p_line.has("action")) {
		return;
	}
	// action 可以是字符串或字符串数组
	Variant a = p_line["action"];
	if (a.get_type() == Variant::STRING) {
		String s = a;
		if (s.length() > 0) {
			emit_signal("action_triggered", s);
			pending_actions.push_back(s);
		}
	} else if (a.get_type() == Variant::ARRAY) {
		Array arr = a;
		for (int i = 0; i < arr.size(); ++i) {
			String s = arr[i];
			if (s.length() > 0) {
				emit_signal("action_triggered", s);
				pending_actions.push_back(s);
			}
		}
	}
}

void CangHaiDialogueRunner::advance() {
	if (finished || waiting_choice) {
		return;
	}
	index += 1;
	if (index >= lines.size()) {
		_finish_or_next();
		return;
	}
	Dictionary line = lines[index];
	if (line.has("choice")) {
		waiting_choice = true;
		_emit_actions_for_line(line);
		Dictionary cur = _make_current();
		emit_signal("choices_shown", Array(cur["choices"]));
		emit_signal("line_shown", cur);
		return;
	}
	_emit_actions_for_line(line);
	emit_signal("line_shown", get_current());
}

void CangHaiDialogueRunner::choose(int64_t p_index) {
	if (!waiting_choice || index < 0 || index >= lines.size()) {
		return;
	}
	Dictionary line = lines[index];
	if (!line.has("choice")) {
		return;
	}
	Array raw = line["choice"];
	if (p_index < 0 || p_index >= raw.size()) {
		return;
	}
	Dictionary c = raw[p_index];
	waiting_choice = false;
	String next_id = c.has("next") ? String(c["next"]) : String();
	if (c.has("action")) {
		Variant a = c["action"];
		if (a.get_type() == Variant::STRING) {
			String s = a;
			if (s.length() > 0) {
				emit_signal("action_triggered", s);
				pending_actions.push_back(s);
			}
		}
	}

	if (next_id.length() > 0) {
		String done_id = current_id;
		emit_signal("dialogue_finished", done_id);
		load_dialogue(next_id);
		return;
	}
	// 无跳转，继续往下走
	advance();
}

void CangHaiDialogueRunner::_finish_or_next() {
	finished = true;
	waiting_choice = false;
	String done_id = current_id;
	if (pending_next.length() > 0) {
		String n = pending_next;
		pending_next = String();
		emit_signal("dialogue_finished", done_id);
		load_dialogue(n);
		return;
	}
	emit_signal("dialogue_finished", done_id);
}

Dictionary CangHaiDialogueRunner::get_current() const {
	return _make_current();
}

Array CangHaiDialogueRunner::take_pending_actions() {
	Array out = pending_actions;
	pending_actions = Array();
	return out;
}

} // namespace godot
