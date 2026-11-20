#include "battle_system.h"

#include "utf8.h"

#include <godot_cpp/core/class_db.hpp>
#include <godot_cpp/variant/utility_functions.hpp>

namespace godot {

void CangHaiBattleSystem::_bind_methods() {
	ClassDB::bind_method(D_METHOD("setup", "party_ids", "enemy_ids", "db", "gs"), &CangHaiBattleSystem::setup);
	ClassDB::bind_method(D_METHOD("start"), &CangHaiBattleSystem::start);
	ClassDB::bind_method(D_METHOD("tick", "delta"), &CangHaiBattleSystem::tick);
	ClassDB::bind_method(D_METHOD("is_waiting_player_input"), &CangHaiBattleSystem::is_waiting_player_input);
	ClassDB::bind_method(D_METHOD("is_finished"), &CangHaiBattleSystem::is_finished);
	ClassDB::bind_method(D_METHOD("get_actor"), &CangHaiBattleSystem::get_actor);
	ClassDB::bind_method(D_METHOD("get_ready_units"), &CangHaiBattleSystem::get_ready_units);
	ClassDB::bind_method(D_METHOD("get_allies"), &CangHaiBattleSystem::get_allies);
	ClassDB::bind_method(D_METHOD("get_enemies"), &CangHaiBattleSystem::get_enemies);
	ClassDB::bind_method(D_METHOD("get_battle_log"), &CangHaiBattleSystem::get_battle_log);
	ClassDB::bind_method(D_METHOD("get_result"), &CangHaiBattleSystem::get_result);
	ClassDB::bind_method(D_METHOD("get_phase"), &CangHaiBattleSystem::get_phase);
	ClassDB::bind_method(D_METHOD("select_skill", "skill_id"), &CangHaiBattleSystem::select_skill);
	ClassDB::bind_method(D_METHOD("select_target", "unit_id"), &CangHaiBattleSystem::select_target);
	ClassDB::bind_method(D_METHOD("confirm_action"), &CangHaiBattleSystem::confirm_action);
	ClassDB::bind_method(D_METHOD("cancel_action"), &CangHaiBattleSystem::cancel_action);
	ClassDB::bind_method(D_METHOD("get_actor_skills"), &CangHaiBattleSystem::get_actor_skills);
	ClassDB::bind_method(D_METHOD("get_valid_targets"), &CangHaiBattleSystem::get_valid_targets);
	ClassDB::bind_method(D_METHOD("get_turn_count"), &CangHaiBattleSystem::get_turn_count);
	ClassDB::bind_method(D_METHOD("get_pending_skill"), &CangHaiBattleSystem::get_pending_skill);
	ClassDB::bind_method(D_METHOD("get_pending_target"), &CangHaiBattleSystem::get_pending_target);
	ClassDB::bind_method(D_METHOD("get_skill_info", "skill_id"), &CangHaiBattleSystem::get_skill_info);
	ClassDB::bind_method(D_METHOD("try_flee"), &CangHaiBattleSystem::try_flee);
	ClassDB::bind_method(D_METHOD("set_auto_apply_result", "v"), &CangHaiBattleSystem::set_auto_apply_result);
	ClassDB::bind_method(D_METHOD("get_auto_apply_result"), &CangHaiBattleSystem::get_auto_apply_result);

	ADD_SIGNAL(MethodInfo("battle_started"));
	ADD_SIGNAL(MethodInfo("turn_ready", PropertyInfo(Variant::STRING, "unit_id")));
	ADD_SIGNAL(MethodInfo("action_performed", PropertyInfo(Variant::STRING, "actor_id"),
			PropertyInfo(Variant::STRING, "skill_id"), PropertyInfo(Variant::ARRAY, "targets")));
	ADD_SIGNAL(MethodInfo("unit_damaged", PropertyInfo(Variant::STRING, "unit_id"),
			PropertyInfo(Variant::INT, "damage"), PropertyInfo(Variant::STRING, "element")));
	ADD_SIGNAL(MethodInfo("unit_healed", PropertyInfo(Variant::STRING, "unit_id"), PropertyInfo(Variant::INT, "amount")));
	ADD_SIGNAL(MethodInfo("unit_died", PropertyInfo(Variant::STRING, "unit_id")));
	ADD_SIGNAL(MethodInfo("log_added", PropertyInfo(Variant::STRING, "text")));
	ADD_SIGNAL(MethodInfo("battle_finished", PropertyInfo(Variant::BOOL, "victory"),
			PropertyInfo(Variant::DICTIONARY, "result")));
}

CangHaiBattleSystem::CangHaiBattleSystem() {}
CangHaiBattleSystem::~CangHaiBattleSystem() {}

void CangHaiBattleSystem::setup(const Array &p_party_ids, const Array &p_enemy_ids,
		const Ref<CangHaiDatabase> &p_db, CangHaiGameState *p_gs) {
	db = p_db;
	gs = p_gs;
	allies.clear();
	enemies.clear();
	battle_log.clear();
	phase = PHASE_IDLE;
	finished = false;
	victory = false;
	turn_count = 0;
	actor.unref();
	pending_skill = String();
	pending_target = String();

	// --- 我方 ---
	for (int i = 0; i < p_party_ids.size(); ++i) {
		String uid = p_party_ids[i];
		Ref<CangHaiBattleUnit> u;
		u.instantiate();
		if (uid == "player") {
			Dictionary stats;
			if (gs != nullptr) {
				stats["id"] = String("player");
				stats["name"] = gs->get_player_name();
				stats["level"] = gs->get_level();
				stats["hp"] = gs->get_hp();
				stats["max_hp"] = gs->get_max_hp();
				stats["mp"] = gs->get_mp();
				stats["max_mp"] = gs->get_max_mp();
			}
			u->setup_from_player(stats);
		} else {
			// 队友:优先读 npcs.json 的 battle 字段,其次退化为默认值。
			// 默认值 80/14/6/101(柔) 是对着 BOSS 单挑/夜袭平衡验证过的。
			String uname = uid;
			String usprite;
			Dictionary nb;
			if (db.is_valid()) {
				Dictionary npc = db->get_npc(uid);
				if (!npc.is_empty()) {
					uname = String(npc.get("name", uid));
					usprite = String(npc.get("sprite", String()));
					if (npc.has("battle") && npc["battle"].get_type() == Variant::DICTIONARY) {
						nb = Dictionary(npc["battle"]);
					}
				}
			}
			int64_t chp = nb.has("hp") ? (int64_t)nb["hp"] : 80;
			int64_t catk = nb.has("atk") ? (int64_t)nb["atk"] : 14;
			int64_t cdef = nb.has("def") ? (int64_t)nb["def"] : 6;
			int64_t cspd = nb.has("spd") ? (int64_t)nb["spd"] : 101;
			u->setup_raw(uid, uname, chp, catk, cdef, cspd, true);
			u->element = element_from_string(nb.has("element") ? String(nb["element"]) : String("rou"));
			u->max_mp = nb.has("mp") ? (int64_t)nb["mp"] : 20;
			u->mp = u->max_mp;
			if (nb.has("level")) {
				u->level = (int64_t)nb["level"];
			}
			u->skill_ids = nb.has("skills") ? Array(nb["skills"])
											: Array{ String("liuyun_zhan"), String("po_feng_jue") };
			u->sprite = usprite.is_empty() ? String("res://assets/char/npc_") + uid + String(".png") : usprite;
		}
		u->is_player = true;
		allies.push_back(u);
	}

	// --- 敌方 ---
	for (int i = 0; i < p_enemy_ids.size(); ++i) {
		String eid = p_enemy_ids[i];
		Ref<CangHaiBattleUnit> u;
		u.instantiate();
		Dictionary data;
		if (db.is_valid()) {
			data = db->get_enemy(eid);
		}
		if (data.is_empty()) {
			data["id"] = eid;
			data["name"] = eid;
			data["hp"] = 50;
			data["atk"] = 10;
			data["def"] = 3;
			data["spd"] = 100;
			data["skills"] = Array{ String("sixiang") };
		}
		u->setup_from_enemy(data);
		if (p_enemy_ids.count(eid) > 1) {
			u->id = eid + String("_") + String::num_int64(i);
		}
		u->gauge = 60.0 * (double)i;
		enemies.push_back(u);
	}

	for (int i = 0; i < allies.size(); ++i) {
		allies[i]->gauge = 120.0 * (double)i;
	}

	_log(String(u8("遭遇战！敌方：")));
	for (int i = 0; i < enemies.size(); ++i) {
		Ref<CangHaiBattleUnit> e = enemies[i];
		_log(String("  ") + e->display_name + String(u8(" (气血 ")) + String::num_int64(e->max_hp) + String(")"));
	}
}

void CangHaiBattleSystem::start() {
	if (phase != PHASE_IDLE) {
		return;
	}
	phase = PHASE_RUNNING;
	finished = false;
	_log(String(u8("战斗开始！")));
	emit_signal("battle_started");
}

String CangHaiBattleSystem::get_phase() const {
	switch (phase) {
		case PHASE_RUNNING: return String("running");
		case PHASE_WAIT_INPUT: return String("wait_input");
		case PHASE_EXECUTING: return String("executing");
		case PHASE_FINISHED: return String("finished");
		default: return String("idle");
	}
}

void CangHaiBattleSystem::_log(const String &p_text) {
	battle_log.push_back(p_text);
	if (battle_log.size() > 200) {
		battle_log.remove_at(0);
	}
	emit_signal("log_added", p_text);
}

Ref<CangHaiBattleUnit> CangHaiBattleSystem::_find_unit(const String &p_id) const {
	for (int i = 0; i < allies.size(); ++i) {
		if (allies[i]->id == p_id) {
			return allies[i];
		}
	}
	for (int i = 0; i < enemies.size(); ++i) {
		if (enemies[i]->id == p_id) {
			return enemies[i];
		}
	}
	return Ref<CangHaiBattleUnit>();
}

Array CangHaiBattleSystem::get_allies() const {
	Array out;
	for (int i = 0; i < allies.size(); ++i) {
		out.push_back(allies[i]);
	}
	return out;
}

Array CangHaiBattleSystem::get_enemies() const {
	Array out;
	for (int i = 0; i < enemies.size(); ++i) {
		out.push_back(enemies[i]);
	}
	return out;
}

Array CangHaiBattleSystem::get_ready_units() const {
	Array out;
	for (int i = 0; i < allies.size(); ++i) {
		if (allies[i]->alive && allies[i]->is_gauge_full()) {
			out.push_back(allies[i]);
		}
	}
	for (int i = 0; i < enemies.size(); ++i) {
		if (enemies[i]->alive && enemies[i]->is_gauge_full()) {
			out.push_back(enemies[i]);
		}
	}
	return out;
}

// --- 主循环 ---------------------------------------------------------------

void CangHaiBattleSystem::tick(double p_delta) {
	if (finished || phase == PHASE_IDLE || phase == PHASE_WAIT_INPUT) {
		return;
	}

	if (phase == PHASE_EXECUTING) {
		exec_timer -= p_delta;
		if (exec_timer <= 0.0) {
			phase = PHASE_RUNNING;
		}
		return;
	}

	for (int i = 0; i < allies.size(); ++i) {
		if (allies[i]->alive) {
			allies[i]->advance_gauge(p_delta);
		}
	}
	for (int i = 0; i < enemies.size(); ++i) {
		if (enemies[i]->alive) {
			enemies[i]->advance_gauge(p_delta);
		}
	}

	if (phase != PHASE_RUNNING) {
		return;
	}

	Ref<CangHaiBattleUnit> ready;
	for (int i = 0; i < allies.size() && ready.is_null(); ++i) {
		if (allies[i]->alive && allies[i]->is_gauge_full()) {
			ready = allies[i];
		}
	}
	for (int i = 0; i < enemies.size() && ready.is_null(); ++i) {
		if (enemies[i]->alive && enemies[i]->is_gauge_full()) {
			ready = enemies[i];
		}
	}
	if (ready.is_null()) {
		return;
	}

	_begin_turn_for(ready);
}

void CangHaiBattleSystem::_begin_turn_for(const Ref<CangHaiBattleUnit> &p_unit) {
	actor = p_unit;
	turn_count += 1;

	if (p_unit->is_stunned()) {
		_log(p_unit->display_name + String(u8(" 处于眩晕，无法行动。")));
		p_unit->reset_gauge();
		p_unit->tick_statuses();
		actor.unref();
		_check_end();
		return;
	}

	// 持续伤害
	Array dots = p_unit->get_dot_damage();
	int64_t poison = (int64_t)dots[0];
	int64_t bleed = (int64_t)dots[1];
	if (poison > 0) {
		int64_t real = p_unit->take_damage(poison);
		_log(p_unit->display_name + String(u8(" 中毒，损失 ")) + String::num_int64(real) + String(u8(" 气血。")));
		emit_signal("unit_damaged", p_unit->id, real, String("rou"));
	}
	if (bleed > 0) {
		int64_t real = p_unit->take_damage(bleed);
		_log(p_unit->display_name + String(u8(" 流血，损失 ")) + String::num_int64(real) + String(u8(" 气血。")));
		emit_signal("unit_damaged", p_unit->id, real, String("gang"));
	}
	if (!p_unit->alive) {
		emit_signal("unit_died", p_unit->id);
		actor.unref();
		_check_end();
		return;
	}

	emit_signal("turn_ready", p_unit->id);

	if (p_unit->is_player) {
		phase = PHASE_WAIT_INPUT;
		pending_skill = String();
		pending_target = String();
		p_unit->selected_skill = String();
		p_unit->selected_target = String();
	} else {
		_do_enemy_turn();
	}
}

// --- 敌方 AI --------------------------------------------------------------

Dictionary CangHaiBattleSystem::_ai_choose(const Ref<CangHaiBattleUnit> &p_unit) {
	Dictionary best;
	double best_score = -1e9;
	bool low_hp = (double)p_unit->hp / (double)p_unit->max_hp < 0.4;

	for (int i = 0; i < p_unit->skill_ids.size(); ++i) {
		String sid = p_unit->skill_ids[i];
		Dictionary sk;
		if (db.is_valid()) {
			sk = db->get_skill(sid);
		}
		if (sk.is_empty()) {
			continue;
		}
		int64_t mp_cost = sk.has("mp_cost") ? (int64_t)sk["mp_cost"] : 0;
		if (p_unit->mp < mp_cost) {
			continue;
		}
		String target = sk.has("target") ? String(sk["target"]) : String("single");
		double power = sk.has("power") ? (double)(int64_t)sk["power"] : 100.0;

		bool is_heal = false;
		if (sk.has("effects")) {
			Array effs = sk["effects"];
			for (int e = 0; e < effs.size(); ++e) {
				Dictionary ef = effs[e];
				if (String(ef.get("kind", String())) == "heal") {
					is_heal = true;
				}
			}
		}
		if (is_heal) {
			if (low_hp) {
				best = sk;
				best_score = 1e8;
			}
			continue;
		}
		if (power <= 0.0) {
			continue;
		}

		double score = power * (1.0 + (double)mp_cost * 0.01);
		if (target == "all_enemy") {
			score *= 1.6;
		}
		score *= 1.0 + (double)UtilityFunctions::randf_range(-0.12, 0.12);
		if (score > best_score) {
			best_score = score;
			best = sk;
		}
	}
	return best;
}

Ref<CangHaiBattleUnit> CangHaiBattleSystem::_pick_enemy_target(const Ref<CangHaiBattleUnit> &p_unit) const {
	Ref<CangHaiBattleUnit> t;
	for (int i = 0; i < allies.size(); ++i) {
		if (!allies[i]->alive) {
			continue;
		}
		if (t.is_null() || allies[i]->hp > t->hp) {
			t = allies[i];
		}
	}
	return t;
}

void CangHaiBattleSystem::_do_enemy_turn() {
	if (actor.is_null()) {
		return;
	}
	Dictionary sk = _ai_choose(actor);
	if (sk.is_empty()) {
		// 无可用招式:普通攻击
		Ref<CangHaiBattleUnit> target = _pick_enemy_target(actor);
		if (target.is_null()) {
			_check_end();
			return;
		}
		int64_t raw = actor->atk;
		int64_t dmg = raw * 100 / (100 + target->def * 4);
		if (dmg < 1) {
			dmg = 1;
		}
		int64_t real = target->take_damage(dmg);
		_log(actor->display_name + String(u8(" 扑上来，对 ")) + target->display_name + String(u8(" 造成 "))
				+ String::num_int64(real) + String(u8(" 点伤害。")));
		emit_signal("unit_damaged", target->id, real, String("gang"));
		if (!target->alive) {
			_log(target->display_name + String(u8(" 力竭倒地！")));
			emit_signal("unit_died", target->id);
		}
		actor->reset_gauge();
		actor->tick_statuses();
		actor.unref();
		phase = PHASE_EXECUTING;
		exec_timer = 0.45;
		_check_end();
		return;
	}

	String skill_id = sk.get("id", String());
	String target_kind = sk.has("target") ? String(sk["target"]) : String("single");

	Ref<CangHaiBattleUnit> self = actor;
	Array target_ids;

	// 消耗内力
	int64_t mp_cost = sk.has("mp_cost") ? (int64_t)sk["mp_cost"] : 0;
	self->consume_mp(mp_cost);

	if (target_kind == "all_enemy") {
		for (int i = 0; i < allies.size(); ++i) {
			if (!allies[i]->alive) {
				continue;
			}
			target_ids.push_back(allies[i]->id);
			_resolve_skill(self, sk, allies[i]);
		}
	} else if (target_kind == "self") {
		target_ids.push_back(self->id);
		_apply_effects(self, sk, self);
		_log(self->display_name + String(u8(" 使出【")) + String(sk.get("name", skill_id)) + String(u8("】。")));
	} else {
		Ref<CangHaiBattleUnit> t = _pick_enemy_target(self);
		if (!t.is_null()) {
			target_ids.push_back(t->id);
			_resolve_skill(self, sk, t);
		}
	}

	emit_signal("action_performed", self->id, skill_id, target_ids);
	self->reset_gauge();
	self->tick_statuses();
	actor.unref();
	phase = PHASE_EXECUTING;
	exec_timer = 0.5;
	_check_end();
}

// --- 伤害结算 -------------------------------------------------------------

int64_t CangHaiBattleSystem::_resolve_skill(const Ref<CangHaiBattleUnit> &p_actor, const Dictionary &p_skill,
		const Ref<CangHaiBattleUnit> &p_target) {
	if (p_target.is_null() || !p_target->alive) {
		return 0;
	}
	String skill_name = p_skill.has("name") ? String(p_skill["name"]) : String(u8("攻击"));
	double power = p_skill.has("power") ? (double)(int64_t)p_skill["power"] : 100.0;
	Element sk_elem = element_from_string(p_skill.has("element") ? String(p_skill["element"]) : String("gang"));

	if (power <= 0.0) {
		_apply_effects(p_actor, p_skill, p_target);
		return 0;
	}

	double atk_val = (double)p_actor->atk * p_actor->get_status_atk_mult();
	double raw = atk_val * power / 100.0;
	double dmg = raw * (1.0 - (double)p_target->def / ((double)p_target->def + 40.0));
	dmg *= element_multiplier(sk_elem, p_target->element);
	dmg *= UtilityFunctions::randf_range(0.9, 1.1);
	int64_t final_dmg = (int64_t)dmg;
	if (final_dmg < 1) {
		final_dmg = 1;
	}

	int64_t real = p_target->take_damage(final_dmg);
	_log(p_actor->display_name + String(u8(" 使出【")) + skill_name + String(u8("】，对 ")) + p_target->display_name
			+ String(u8(" 造成 ")) + String::num_int64(real) + String(u8(" 点伤害。")));
	emit_signal("unit_damaged", p_target->id, real, element_to_string(sk_elem));
	if (!p_target->alive) {
		_log(p_target->display_name + String(u8(" 力竭倒地！")));
		emit_signal("unit_died", p_target->id);
	}

	_apply_effects(p_actor, p_skill, p_target);
	return real;
}

void CangHaiBattleSystem::_apply_effects(const Ref<CangHaiBattleUnit> &p_actor, const Dictionary &p_skill,
		const Ref<CangHaiBattleUnit> &p_target) {
	if (!p_skill.has("effects")) {
		return;
	}
	Array effs = p_skill["effects"];
	String skill_name = p_skill.has("name") ? String(p_skill["name"]) : String(u8("招式"));
	for (int i = 0; i < effs.size(); ++i) {
		Dictionary ef = effs[i];
		String kind = ef.has("kind") ? String(ef["kind"]) : String();
		int64_t value = ef.has("value") ? (int64_t)ef["value"] : 0;
		int64_t turns = ef.has("turns") ? (int64_t)ef["turns"] : 2;

		// 可选命中概率:JSON 里不写就是 100%。
		// 用于「低概率控制」这类效果,避免出现 100% 眩晕把玩家锁死。
		if (ef.has("chance")) {
			double chance = (double)((ef["chance"].get_type() == Variant::FLOAT)
							? (double)ef["chance"]
							: (double)(int64_t)ef["chance"]);
			if (chance <= 0.0) {
				continue;
			}
			if (chance < 1.0 && (double)UtilityFunctions::randf() > chance) {
				continue; // 未触发
			}
		}

		if (kind == "heal") {
			int64_t healed = p_target->heal(value);
			_log(p_target->display_name + String(u8(" 回复 ")) + String::num_int64(healed) + String(u8(" 点气血。")));
			emit_signal("unit_healed", p_target->id, healed);
		} else if (kind == "mp") {
			p_target->restore_mp(value);
			_log(p_target->display_name + String(u8(" 回复 ")) + String::num_int64(value) + String(u8(" 点内力。")));
		} else if (kind == "buff") {
			String stat = ef.has("stat") ? String(ef["stat"]) : String("atk");
			p_target->apply_status("buff", stat, value, turns);
			_log(p_target->display_name + String(u8(" 获得强化。")));
		} else if (kind == "debuff") {
			String stat = ef.has("stat") ? String(ef["stat"]) : String("atk");
			p_target->apply_status("debuff", stat, value, turns);
			_log(p_target->display_name + String(u8(" 受【")) + skill_name + String(u8("】影响，陷入削弱。")));
		} else if (kind == "status") {
			String st = ef.has("status") ? String(ef["status"]) : String("poison");
			p_target->apply_status(st, String(), value, turns);
			String cn = st;
			if (st == "poison") cn = String(u8("中毒"));
			else if (st == "bleed") cn = String(u8("流血"));
			else if (st == "stun") cn = String(u8("眩晕"));
			else if (st == "guard") cn = String(u8("护体"));
			else if (st == "haste") cn = String(u8("加速"));
			_log(p_target->display_name + String(u8(" 陷入【")) + cn + String(u8("】状态。")));
		} else if (kind == "gauge") {
			p_actor->add_gauge((double)value);
		}
	}
}

// --- 玩家输入 -------------------------------------------------------------

Array CangHaiBattleSystem::get_actor_skills() const {
	if (actor.is_null()) {
		return Array();
	}
	Array out;
	for (int i = 0; i < actor->skill_ids.size(); ++i) {
		Dictionary sk;
		if (db.is_valid()) {
			sk = db->get_skill(actor->skill_ids[i]);
		}
		if (sk.is_empty()) {
			continue;
		}
		int64_t cost = sk.has("mp_cost") ? (int64_t)sk["mp_cost"] : 0;
		Dictionary entry = sk;
		entry["affordable"] = actor->mp >= cost;
		out.push_back(entry);
	}
	return out;
}

Dictionary CangHaiBattleSystem::get_skill_info(const String &p_skill_id) const {
	if (!db.is_valid()) {
		return Dictionary();
	}
	return db->get_skill(p_skill_id);
}

Array CangHaiBattleSystem::_valid_targets_for(const Ref<CangHaiBattleUnit> &p_unit, const Dictionary &p_skill) const {
	Array out;
	if (p_unit.is_null()) {
		return out;
	}
	String tk = p_skill.has("target") ? String(p_skill["target"]) : String("single");
	if (tk == "self") {
		out.push_back(p_unit);
		return out;
	}
	bool use_allies = p_unit->is_player;
	if (tk == "ally") {
		use_allies = p_unit->is_player;
	}
	const Vector<Ref<CangHaiBattleUnit>> &pool = (tk == "ally")
			? (p_unit->is_player ? allies : enemies)
			: (p_unit->is_player ? enemies : allies);
	(void)use_allies;
	for (int i = 0; i < pool.size(); ++i) {
		if (pool[i]->alive) {
			out.push_back(pool[i]);
		}
	}
	return out;
}

Array CangHaiBattleSystem::get_valid_targets() const {
	if (actor.is_null() || pending_skill.is_empty() || !db.is_valid()) {
		return Array();
	}
	Dictionary sk = db->get_skill(pending_skill);
	if (sk.is_empty()) {
		return Array();
	}
	return _valid_targets_for(actor, sk);
}

void CangHaiBattleSystem::select_skill(const String &p_skill_id) {
	if (phase != PHASE_WAIT_INPUT || actor.is_null()) {
		return;
	}
	if (!db.is_valid()) {
		return;
	}
	Dictionary sk = db->get_skill(p_skill_id);
	if (sk.is_empty()) {
		return;
	}
	int64_t cost = sk.has("mp_cost") ? (int64_t)sk["mp_cost"] : 0;
	if (actor->mp < cost) {
		_log(String(u8("内力不足，无法使用【")) + String(sk.get("name", p_skill_id)) + String(u8("】。")));
		return;
	}
	pending_skill = p_skill_id;
	pending_target = String();
	actor->selected_skill = p_skill_id;

	String tk = sk.has("target") ? String(sk["target"]) : String("single");
	if (tk == "self" || tk == "all_enemy") {
		Array ts = _valid_targets_for(actor, sk);
		if (ts.size() > 0) {
			Ref<CangHaiBattleUnit> t = ts[0];
			pending_target = t->id;
			actor->selected_target = t->id;
		}
	}
}

void CangHaiBattleSystem::select_target(const String &p_unit_id) {
	if (phase != PHASE_WAIT_INPUT || actor.is_null() || pending_skill.is_empty()) {
		return;
	}
	Ref<CangHaiBattleUnit> t = _find_unit(p_unit_id);
	if (t.is_null() || !t->alive) {
		return;
	}
	pending_target = p_unit_id;
	actor->selected_target = p_unit_id;
}

void CangHaiBattleSystem::cancel_action() {
	if (phase != PHASE_WAIT_INPUT) {
		return;
	}
	pending_skill = String();
	pending_target = String();
	if (!actor.is_null()) {
		actor->selected_skill = String();
		actor->selected_target = String();
	}
}

void CangHaiBattleSystem::confirm_action() {
	if (phase != PHASE_WAIT_INPUT || actor.is_null()) {
		return;
	}
	if (pending_skill.is_empty() || !db.is_valid()) {
		return;
	}
	Dictionary sk = db->get_skill(pending_skill);
	if (sk.is_empty()) {
		return;
	}
	int64_t cost = sk.has("mp_cost") ? (int64_t)sk["mp_cost"] : 0;
	if (actor->mp < cost) {
		return;
	}
	actor->consume_mp(cost);

	String tk = sk.has("target") ? String(sk["target"]) : String("single");
	String skill_id = pending_skill;
	Ref<CangHaiBattleUnit> self = actor;
	Array target_ids;

	if (tk == "single" || tk == "ally") {
		Ref<CangHaiBattleUnit> t = _find_unit(pending_target);
		if (t.is_null() || !t->alive) {
			Array ts = _valid_targets_for(self, sk);
			if (ts.size() > 0) {
				t = ts[0];
			}
		}
		if (!t.is_null()) {
			target_ids.push_back(t->id);
			_resolve_skill(self, sk, t);
		}
	} else if (tk == "self") {
		target_ids.push_back(self->id);
		_apply_effects(self, sk, self);
		_log(self->display_name + String(u8(" 使出【")) + String(sk.get("name", skill_id)) + String(u8("】。")));
	} else {
		Array targets = _valid_targets_for(self, sk);
		for (int i = 0; i < targets.size(); ++i) {
			Ref<CangHaiBattleUnit> t = targets[i];
			target_ids.push_back(t->id);
			_resolve_skill(self, sk, t);
		}
	}

	int64_t gauge_back = sk.has("gauge_back") ? (int64_t)sk["gauge_back"] : 0;
	self->reset_gauge();
	if (gauge_back > 0) {
		self->add_gauge((double)gauge_back);
	}
	self->tick_statuses();

	emit_signal("action_performed", self->id, skill_id, target_ids);

	pending_skill = String();
	pending_target = String();
	actor.unref();
	phase = PHASE_EXECUTING;
	exec_timer = 0.5;
	_check_end();
}

// --- 结束判定 -------------------------------------------------------------

void CangHaiBattleSystem::_check_end() {
	if (finished) {
		return;
	}
	bool any_ally = false;
	bool any_enemy = false;
	for (int i = 0; i < allies.size(); ++i) {
		if (allies[i]->alive) {
			any_ally = true;
		}
	}
	for (int i = 0; i < enemies.size(); ++i) {
		if (enemies[i]->alive) {
			any_enemy = true;
		}
	}
	if (any_ally && any_enemy) {
		return;
	}

	finished = true;
	phase = PHASE_FINISHED;
	victory = any_ally && !any_enemy;

	if (victory) {
		_log(String(u8("战斗胜利！")));
	} else {
		_log(String(u8("力竭倒下……")));
	}

	Dictionary result = get_result();

	if (auto_apply_result && gs != nullptr) {
		if (victory) {
			gs->add_exp((int64_t)result["exp"]);
			gs->add_silver((int64_t)result["silver"]);
			Array drops = result["drops"];
			for (int i = 0; i < drops.size(); ++i) {
				Dictionary d = drops[i];
				gs->add_item(String(d["id"]), (int64_t)d["count"]);
			}
			if (allies.size() > 0) {
				Ref<CangHaiBattleUnit> p = allies[0];
				gs->set_hp(p->hp > 0 ? p->hp : 1);
				gs->set_mp(p->mp);
			}
		} else {
			gs->set_hp(1);
		}
	}

	emit_signal("battle_finished", victory, result);
}

Dictionary CangHaiBattleSystem::get_result() const {
	Dictionary r;
	r["victory"] = victory;
	int64_t exp = 0;
	int64_t silver = 0;
	Array drops;
	Array killed;

	for (int i = 0; i < enemies.size(); ++i) {
		Ref<CangHaiBattleUnit> e = enemies[i];
		if (e->alive) {
			continue;
		}
		exp += e->exp_reward;
		silver += e->silver_reward;
		killed.push_back(e->id);

		for (int d = 0; d < e->drops.size(); ++d) {
			Dictionary drop = e->drops[d];
			double chance = drop.has("chance") ? (double)drop["chance"] : 1.0;
			double roll = (double)UtilityFunctions::randf();
			if (roll <= chance) {
				Dictionary got;
				got["id"] = drop.get("item", String());
				got["count"] = drop.has("count") ? (int64_t)drop["count"] : 1;
				drops.push_back(got);
			}
		}
	}
	r["exp"] = exp;
	r["silver"] = silver;
	r["drops"] = drops;
	r["killed"] = killed;
	r["turns"] = turn_count;
	return r;
}

bool CangHaiBattleSystem::try_flee() {
	if (phase != PHASE_WAIT_INPUT || actor.is_null()) {
		return false;
	}
	bool ok = UtilityFunctions::randf() < 0.5;
	if (ok) {
		_log(String(u8("且战且退，脱离了战斗。")));
		victory = false;
		finished = true;
		phase = PHASE_FINISHED;
		Dictionary result = get_result();
		result["fled"] = true;
		emit_signal("battle_finished", false, result);
	} else {
		_log(String(u8("逃跑失败！")));
		actor.unref();
		phase = PHASE_RUNNING;
	}
	return ok;
}

} // namespace godot
