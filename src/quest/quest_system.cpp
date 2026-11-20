#include "quest_system.h"

#include "utf8.h"

#include <godot_cpp/core/class_db.hpp>
#include <godot_cpp/variant/utility_functions.hpp>

namespace godot {

void CangHaiQuestSystem::_bind_methods() {
	ClassDB::bind_method(D_METHOD("setup", "db", "state"), &CangHaiQuestSystem::setup);
	ClassDB::bind_method(D_METHOD("is_ready_to_use"), &CangHaiQuestSystem::is_ready_to_use);
	ClassDB::bind_method(D_METHOD("accept_quest", "quest_id"), &CangHaiQuestSystem::accept_quest);
	ClassDB::bind_method(D_METHOD("complete_quest", "quest_id"), &CangHaiQuestSystem::complete_quest);
	ClassDB::bind_method(D_METHOD("get_quest_state", "quest_id"), &CangHaiQuestSystem::get_quest_state);
	ClassDB::bind_method(D_METHOD("report_event", "kind", "target", "count"), &CangHaiQuestSystem::report_event, DEFVAL(1));
	ClassDB::bind_method(D_METHOD("get_active_quests"), &CangHaiQuestSystem::get_active_quests);
	ClassDB::bind_method(D_METHOD("get_completed_quest_ids"), &CangHaiQuestSystem::get_completed_quest_ids);
	ClassDB::bind_method(D_METHOD("get_last_message"), &CangHaiQuestSystem::get_last_message);
	ClassDB::bind_method(D_METHOD("get_quest_objectives", "quest_id"), &CangHaiQuestSystem::get_quest_objectives);
	ClassDB::bind_method(D_METHOD("to_dict"), &CangHaiQuestSystem::to_dict);
	ClassDB::bind_method(D_METHOD("from_dict", "data"), &CangHaiQuestSystem::from_dict);

	ADD_SIGNAL(MethodInfo("quest_accepted", PropertyInfo(Variant::STRING, "quest_id")));
	ADD_SIGNAL(MethodInfo("quest_completed", PropertyInfo(Variant::STRING, "quest_id")));
	ADD_SIGNAL(MethodInfo("quest_ready", PropertyInfo(Variant::STRING, "quest_id")));
	ADD_SIGNAL(MethodInfo("objective_updated", PropertyInfo(Variant::STRING, "quest_id")));
}

CangHaiQuestSystem::CangHaiQuestSystem() {}
CangHaiQuestSystem::~CangHaiQuestSystem() {}

void CangHaiQuestSystem::setup(const Ref<CangHaiDatabase> &p_db, CangHaiGameState *p_state) {
	db = p_db;
	state = p_state;
	progress.clear();
}

void CangHaiQuestSystem::accept_quest(const String &p_quest_id) {
	if (!is_ready_to_use()) {
		return;
	}
	Dictionary q = db->get_quest(p_quest_id);
	if (q.is_empty()) {
		UtilityFunctions::printerr(u8("[Quest] 未知任务: "), p_quest_id);
		return;
	}
	if (progress.has(p_quest_id)) {
		return;
	}

	Array objectives = q.has("objectives") ? Array(q["objectives"]) : Array();
	Array counts;
	for (int i = 0; i < objectives.size(); ++i) {
		Dictionary obj = objectives[i];
		String kind = obj.has("kind") ? String(obj["kind"]) : String();
		bool init_done = false;
		if (kind == "flag" && obj.has("target")) {
			init_done = state->get_flag(String(obj["target"]));
		}
		counts.push_back(init_done ? 1 : 0);
	}

	Dictionary prog;
	prog["id"] = p_quest_id;
	prog["state"] = String("active");
	prog["counts"] = counts;
	prog["goal_met"] = false;
	progress[p_quest_id] = prog;

	last_message = String(u8("接取任务：")) + String(q.get("name", p_quest_id));
	emit_signal("quest_accepted", p_quest_id);
	_refresh_quest(p_quest_id);
}

void CangHaiQuestSystem::complete_quest(const String &p_quest_id) {
	if (!is_ready_to_use() || !progress.has(p_quest_id)) {
		return;
	}
	Dictionary prog = progress[p_quest_id];
	String st = prog.get("state", String());
	if (st != "ready") {
		return;
	}
	Dictionary q = db->get_quest(p_quest_id);
	if (q.is_empty()) {
		return;
	}

	if (q.has("rewards")) {
		Dictionary rew = q["rewards"];
		if (rew.has("silver")) {
			state->add_silver((int64_t)rew["silver"]);
		}
		if (rew.has("exp")) {
			state->add_exp((int64_t)rew["exp"]);
		}
		if (rew.has("items")) {
			Array its = rew["items"];
			for (int i = 0; i < its.size(); ++i) {
				Dictionary it = its[i];
				if (it.has("id")) {
					int64_t cnt = it.has("count") ? (int64_t)it["count"] : 1;
					state->add_item(String(it["id"]), cnt);
				}
			}
		}
	}

	prog["state"] = String("completed");
	progress[p_quest_id] = prog;
	state->set_flag(String("quest_done_") + p_quest_id, true);

	last_message = String(u8("完成任务：")) + String(q.get("name", p_quest_id));
	emit_signal("quest_completed", p_quest_id);
}

String CangHaiQuestSystem::get_quest_state(const String &p_quest_id) const {
	if (!progress.has(p_quest_id)) {
		return String("inactive");
	}
	Dictionary prog = progress[p_quest_id];
	return prog.get("state", String("inactive"));
}

void CangHaiQuestSystem::report_event(const String &p_kind, const String &p_target, int64_t p_count) {
	if (!is_ready_to_use()) {
		return;
	}
	Array ids = progress.keys();
	for (int i = 0; i < ids.size(); ++i) {
		String qid = ids[i];
		Dictionary prog = progress[qid];
		if (String(prog.get("state", String())) != "active") {
			continue;
		}
		Dictionary q = db->get_quest(qid);
		if (q.is_empty() || !q.has("objectives")) {
			continue;
		}
		Array objectives = q["objectives"];
		Array counts = prog.has("counts") ? Array(prog["counts"]) : Array();
		bool changed = false;

		for (int j = 0; j < objectives.size(); ++j) {
			Dictionary obj = objectives[j];
			String kind = obj.has("kind") ? String(obj["kind"]) : String();
			String target = obj.has("target") ? String(obj["target"]) : String();
			// flag 类目标:事件名就是 flag 名
			if (kind == "flag" && p_kind == "flag" && target == p_target) {
				if (j < counts.size() && (int64_t)counts[j] < 1) {
					counts[j] = 1;
					changed = true;
				}
				continue;
			}
			if (kind != p_kind || target != p_target) {
				continue;
			}
			int64_t need = obj.has("count") ? (int64_t)obj["count"] : 1;
			int64_t cur = (j < counts.size()) ? (int64_t)counts[j] : 0;
			if (cur >= need) {
				continue;
			}
			cur += p_count;
			if (cur > need) {
				cur = need;
			}
			counts[j] = cur;
			changed = true;
		}

		if (changed) {
			prog["counts"] = counts;
			progress[qid] = prog;
			emit_signal("objective_updated", qid);
			_refresh_quest(qid);
		}
	}
}

bool CangHaiQuestSystem::_check_ready(const String &p_quest_id, const Dictionary &p_quest, Dictionary &r_prog) {
	(void)p_quest_id;
	Array objectives = p_quest.has("objectives") ? Array(p_quest["objectives"]) : Array();
	Array counts = r_prog.has("counts") ? Array(r_prog["counts"]) : Array();
	if (objectives.size() == 0) {
		return true;
	}
	for (int i = 0; i < objectives.size(); ++i) {
		Dictionary obj = objectives[i];
		int64_t need = obj.has("count") ? (int64_t)obj["count"] : 1;
		int64_t cur = (i < counts.size()) ? (int64_t)counts[i] : 0;
		if (cur < need) {
			return false;
		}
	}
	return true;
}

void CangHaiQuestSystem::_refresh_quest(const String &p_quest_id) {
	if (!progress.has(p_quest_id)) {
		return;
	}
	Dictionary prog = progress[p_quest_id];
	if (String(prog.get("state", String())) != "active") {
		return;
	}
	Dictionary q = db->get_quest(p_quest_id);
	if (q.is_empty()) {
		return;
	}
	// 同步 flag 类目标
	Array objectives = q.has("objectives") ? Array(q["objectives"]) : Array();
	Array counts = prog.has("counts") ? Array(prog["counts"]) : Array();
	for (int i = 0; i < objectives.size() && i < counts.size(); ++i) {
		Dictionary obj = objectives[i];
		String kind = obj.has("kind") ? String(obj["kind"]) : String();
		if (kind == "flag" && obj.has("target")) {
			if (state->get_flag(String(obj["target"]))) {
				counts[i] = 1;
			}
		}
	}
	prog["counts"] = counts;

	bool ready = _check_ready(p_quest_id, q, prog);
	bool was = prog.has("goal_met") ? (bool)prog["goal_met"] : false;
	prog["goal_met"] = ready;
	if (ready && !was) {
		prog["state"] = String("ready");
		last_message = String(u8("任务可交付: ")) + String(q.get("name", p_quest_id));
		progress[p_quest_id] = prog;
		emit_signal("quest_ready", p_quest_id);
		return;
	}
	progress[p_quest_id] = prog;
}

Array CangHaiQuestSystem::get_active_quests() const {
	Array out;
	if (!is_ready_to_use()) {
		return out;
	}
	Array ids = progress.keys();
	for (int i = 0; i < ids.size(); ++i) {
		String qid = ids[i];
		Dictionary prog = progress[qid];
		String st = prog.get("state", String());
		if (st != "active" && st != "ready") {
			continue;
		}
		Dictionary q = db->get_quest(qid);
		if (q.is_empty()) {
			continue;
		}
		Dictionary entry;
		entry["id"] = qid;
		entry["name"] = q.get("name", qid);
		entry["desc"] = q.get("desc", String());
		entry["state"] = st;
		entry["type"] = q.get("type", String("side"));
		entry["objectives"] = get_quest_objectives(qid);
		out.push_back(entry);
	}
	return out;
}

Array CangHaiQuestSystem::get_completed_quest_ids() const {
	Array out;
	Array ids = progress.keys();
	for (int i = 0; i < ids.size(); ++i) {
		Dictionary prog = progress[ids[i]];
		if (String(prog.get("state", String())) == "completed") {
			out.push_back(ids[i]);
		}
	}
	return out;
}

Array CangHaiQuestSystem::get_quest_objectives(const String &p_quest_id) const {
	Array out;
	if (!is_ready_to_use() || !progress.has(p_quest_id)) {
		return out;
	}
	Dictionary prog = progress[p_quest_id];
	Dictionary q = db->get_quest(p_quest_id);
	if (q.is_empty() || !q.has("objectives")) {
		return out;
	}
	Array objectives = q["objectives"];
	Array counts = prog.has("counts") ? Array(prog["counts"]) : Array();
	for (int i = 0; i < objectives.size(); ++i) {
		Dictionary obj = objectives[i];
		int64_t need = obj.has("count") ? (int64_t)obj["count"] : 1;
		int64_t cur = (i < counts.size()) ? (int64_t)counts[i] : 0;
		Dictionary e;
		e["desc"] = obj.get("desc", String());
		e["current"] = cur;
		e["need"] = need;
		e["done"] = cur >= need;
		out.push_back(e);
	}
	return out;
}

Dictionary CangHaiQuestSystem::to_dict() const {
	Dictionary d;
	d["progress"] = progress;
	return d;
}

void CangHaiQuestSystem::from_dict(const Dictionary &p_data) {
	if (p_data.has("progress")) {
		progress = Dictionary(p_data["progress"]);
	}
}

} // namespace godot
