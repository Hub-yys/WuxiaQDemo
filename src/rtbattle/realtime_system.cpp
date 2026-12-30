#include "realtime_system.h"

#include <godot_cpp/core/class_db.hpp>
#include <godot_cpp/variant/utility_functions.hpp>

#include "../game_database.h"
#include "../game_state.h"

namespace godot {

void CangHaiRTSystem::_bind_methods() {
	ClassDB::bind_method(D_METHOD("setup", "db", "state"), &CangHaiRTSystem::setup);
	ClassDB::bind_method(D_METHOD("begin", "enemy_ids", "player_pos"), &CangHaiRTSystem::begin);
	ClassDB::bind_method(D_METHOD("clear"), &CangHaiRTSystem::clear);
	ClassDB::bind_method(D_METHOD("tick", "delta", "positions"), &CangHaiRTSystem::tick);
	ClassDB::bind_method(D_METHOD("player_cast", "skill_id", "aim_dir"), &CangHaiRTSystem::player_cast);
	ClassDB::bind_method(D_METHOD("enemy_act", "unit"), &CangHaiRTSystem::enemy_act);
	ClassDB::bind_method(D_METHOD("find_unit", "id"), &CangHaiRTSystem::find_unit);
	ClassDB::bind_method(D_METHOD("get_enemies"), &CangHaiRTSystem::get_enemies);
	ClassDB::bind_method(D_METHOD("get_player"), &CangHaiRTSystem::get_player);
	ClassDB::bind_method(D_METHOD("is_finished"), &CangHaiRTSystem::is_finished);
	ClassDB::bind_method(D_METHOD("is_victory"), &CangHaiRTSystem::is_victory);
	ClassDB::bind_method(D_METHOD("get_last_error"), &CangHaiRTSystem::get_last_error);
	ClassDB::bind_method(D_METHOD("settle"), &CangHaiRTSystem::settle);
}

void CangHaiRTSystem::setup(const Ref<CangHaiDatabase> &p_db, CangHaiGameState *p_state) {
	db = p_db;
	state = p_state;
}

void CangHaiRTSystem::clear() {
	enemies.clear();
	allies.clear();
	player.unref();
	battle_time = 0.0;
	finished = false;
	victory = false;
	killed_ids.clear();
	exp_gained = 0;
	silver_gained = 0;
	last_error = String();
}

void CangHaiRTSystem::begin(const Array &p_enemy_ids, const Vector2 &p_player_pos) {
	clear();

	if (state != nullptr) {
		Dictionary pd;
		pd["player_name"] = state->get_player_name();
		pd["level"] = state->get_level();
		pd["hp"] = state->get_hp();
		pd["max_hp"] = state->get_max_hp();
		pd["mp"] = state->get_mp();
		pd["max_mp"] = state->get_max_mp();
		// 玩家攻击力/防御随等级成长（原回合制在 battle_unit 里算，这里内联）
		int64_t lv = state->get_level();
		pd["atk"] = 12 + lv * 3;
		pd["def"] = 4 + lv * 2;
		Ref<CangHaiRTUnit> pu;
		pu.instantiate();
		pu->apply_player_data(pd);
		pu->position = p_player_pos;
		pu->facing = Vector2(0, 1);
		player = pu;
	}

	for (int i = 0; i < p_enemy_ids.size(); ++i) {
		String eid = p_enemy_ids[i];
		Dictionary ed;
		if (db.is_valid()) {
			ed = db->get_enemy(eid);
		}
		if (ed.is_empty()) {
			UtilityFunctions::printerr(u8"[RTBattle] 未知敌人 id: ", eid);
			continue;
		}
		Ref<CangHaiRTUnit> eu;
		eu.instantiate();
		eu->apply_enemy_data(ed, eid);
		// 敌人沿玩家右侧扇形展开，避免完全重叠
		// 围在玩家周围 70~110px：既在近战范围内（92px 起可打），
		// 又不会全部叠在同一个点。角度分散避免一条线。
		double ang = -0.5 + (double)i * 1.0;
		double rad = 78.0 + (double)i * 14.0;
		eu->position = p_player_pos + Vector2(cos(ang) * rad, sin(ang) * rad);
		eu->facing = Vector2(-1, 0);
		enemies.push_back(eu);
	}
}

Ref<CangHaiRTUnit> CangHaiRTSystem::find_unit(const String &p_id) const {
	if (player.is_valid() && player->id == p_id) {
		return player;
	}
	for (int i = 0; i < enemies.size(); ++i) {
		Ref<CangHaiRTUnit> u = enemies[i];
		if (u.is_valid() && u->id == p_id) {
			return u;
		}
	}
	for (int i = 0; i < allies.size(); ++i) {
		Ref<CangHaiRTUnit> u = allies[i];
		if (u.is_valid() && u->id == p_id) {
			return u;
		}
	}
	return Ref<CangHaiRTUnit>();
}

Array CangHaiRTSystem::_units_in_radius(const Vector2 &p_origin, double p_radius, bool p_want_enemy) const {
	Array out;
	const Array &src = p_want_enemy ? enemies : allies;
	for (int i = 0; i < src.size(); ++i) {
		Ref<CangHaiRTUnit> u = src[i];
		if (!u.is_valid() || !u->alive) {
			continue;
		}
		if (u->position.distance_to(p_origin) <= p_radius) {
			out.push_back(u);
		}
	}
	// 玩家自己也参与"敌方"判定（敌人打玩家时 want_enemy=false 走 allies，
	// 但玩家不在 allies 里，这里补上）
	if (!p_want_enemy && player.is_valid() && player->alive) {
		if (player->position.distance_to(p_origin) <= p_radius) {
			out.push_back(player);
		}
	}
	return out;
}

int64_t CangHaiRTSystem::_deal(const Ref<CangHaiRTUnit> &p_target, int64_t p_raw, Element p_element,
		Array &r_events, const String &p_source_id) {
	if (!p_target.is_valid() || !p_target->alive) {
		return 0;
	}
	int64_t real = p_target->take_damage(p_raw, p_element);
	if (real <= 0) {
		return 0;
	}
	Dictionary ev;
	ev["kind"] = String("damage");
	ev["target"] = p_target->id;
	ev["amount"] = real;
	ev["element"] = element_to_string(p_element);
	ev["crit"] = (element_multiplier(p_element, p_target->element) > 1.0);
	r_events.push_back(ev);

	if (!p_target->alive) {
		// 击杀登记放在这里：_deal 是所有伤害的唯一出口，
		// 无论伤害来自普攻/招式/毒，都能保证 settle() 拿到正确的击杀列表。
		if (p_target->is_enemy && !killed_ids.has(p_target->id)) {
			killed_ids.push_back(p_target->id);
		}
		Dictionary d;
		d["kind"] = String("died");
		d["target"] = p_target->id;
		r_events.push_back(d);
	}
	return real;
}

void CangHaiRTSystem::_apply_skill_effects(const Dictionary &p_skill, const Ref<CangHaiRTUnit> &p_actor,
		const Ref<CangHaiRTUnit> &p_target, Array &r_events) {
	if (!p_skill.has("effects") || !p_target.is_valid()) {
		return;
	}
	Array effs = p_skill["effects"];
	for (int i = 0; i < effs.size(); ++i) {
		Dictionary ef = effs[i];
		String kind = ef.has("kind") ? String(ef["kind"]) : String();
		double chance = ef.has("chance") ? (double)ef["chance"] : 1.0;
		if (chance < 1.0 && (double)UtilityFunctions::randf() > chance) {
			continue;
		}

		if (kind == "heal") {
			int64_t v = ef.has("value") ? (int64_t)ef["value"] : 0;
			int64_t before = p_target->hp;
			// 治疗直接改 hp，绕过 take_damage 的无敌帧
			p_target->set_hp_safe(p_target->hp + v);
			int64_t real = p_target->hp - before;
			if (real > 0) {
				Dictionary ev;
				ev["kind"] = String("heal");
				ev["target"] = p_target->id;
				ev["amount"] = real;
				r_events.push_back(ev);
			}
		} else if (kind == "status") {
			String st = ef.has("status") ? String(ef["status"]) : String();
			int64_t v = ef.has("value") ? (int64_t)ef["value"] : 0;
			// 原数据用 turns 表示回合，实时里 1 回合约 2.5 秒
			double turns = ef.has("turns") ? (double)ef["turns"] : 1.0;
			double dur = turns * 2.5;
			if (st == "poison") {
				p_target->apply_poison(v > 0 ? v : 6, dur);
			} else if (st == "stun") {
				p_target->set_stun(dur * 0.5);
			}
		} else if (kind == "buff" || kind == "debuff") {
			String stat = ef.has("stat") ? String(ef["stat"]) : String("def");
			int64_t v = ef.has("value") ? (int64_t)ef["value"] : 0;
			double turns = ef.has("turns") ? (double)ef["turns"] : 1.0;
			p_target->apply_buff(stat, v, turns * 2.5);
		}
	}
}

Array CangHaiRTSystem::player_cast(const String &p_skill_id, const Vector2 &p_aim_dir) {
	Array events;
	last_error = String();

	if (!player.is_valid() || !player->alive) {
		last_error = String(u8("玩家已倒下"));
		return events;
	}
	if (!player->is_actionable()) {
		last_error = String(u8("眩晕中，无法行动"));
		return events;
	}

	Vector2 dir = p_aim_dir;
	if (dir.length_squared() < 0.001) {
		dir = player->facing;
	} else {
		dir = dir.normalized();
	}
	player->facing = dir;

	// --- 普攻 ---
	if (p_skill_id == String()) {
		if (!player->try_start_attack()) {
			last_error = String(u8("普攻冷却中"));
			return events;
		}
		double range = RT_MELEE_RANGE;
		// 只打朝向前方 120 度扇区内的敌人
		Array hit;
		for (int i = 0; i < enemies.size(); ++i) {
			Ref<CangHaiRTUnit> e = enemies[i];
			if (!e.is_valid() || !e->alive) continue;
			Vector2 to = e->position - player->position;
			if (to.length() > range) continue;
			if (to.length() > 0.001 && dir.dot(to.normalized()) < 0.5) continue;
			hit.push_back(e);
		}
		Dictionary sk;
		sk["id"] = String("attack");
		sk["name"] = String(u8"剑击");
		for (int i = 0; i < hit.size(); ++i) {
			Ref<CangHaiRTUnit> e = hit[i];
			int64_t raw = player->get_stat("atk") * 100 / 100;
			_deal(e, raw, player->element, events, player->id);
		}
		Dictionary sev;
		sev["kind"] = String("skill");
		sev["actor"] = player->id;
		sev["skill"] = String("attack");
		sev["name"] = String(u8"剑击");
		sev["hits"] = hit.size();
		events.push_front(sev);
		_check_finished();
		return events;
	}

	// --- 招式 ---
	Dictionary sk;
	if (db.is_valid()) {
		sk = db->get_skill(p_skill_id);
	}
	if (sk.is_empty()) {
		last_error = String(u8("未知招式: ")) + p_skill_id;
		return events;
	}
	if (!player->can_use_skill(p_skill_id)) {
		last_error = String(u8("招式冷却中"));
		return events;
	}
	int64_t mp_cost = sk.has("mp_cost") ? (int64_t)sk["mp_cost"] : 0;
	if (player->mp < mp_cost) {
		last_error = String(u8("内力不足"));
		return events;
	}

	// 扣内力 + 起冷却
	player->mp -= mp_cost;
	double power = sk.has("power") ? (double)(int64_t)sk["power"] : 100.0;
	// 威力越高冷却越长；轻功/治疗固定较短
	double cd = RT_SKILL_COOLDOWN_BASE + power / 260.0;
	if (mp_cost > 0) cd += 0.15;
	player->start_skill_cd(p_skill_id, cd);

	Element el = element_from_string(sk.has("element") ? String(sk["element"]) : String("gang"));
	TargetType tt = target_from_string(sk.has("target") ? String(sk["target"]) : String("single"));
	SkillType stype = skill_type_from_string(sk.has("type") ? String(sk["type"]) : String("external"));

	int64_t base_atk = player->get_stat("atk");
	int64_t raw = (int64_t)((double)base_atk * power / 100.0);

	String sk_name = sk.has("name") ? String(sk["name"]) : p_skill_id;
	Dictionary sev;
	sev["kind"] = String("skill");
	sev["actor"] = player->id;
	sev["skill"] = p_skill_id;
	sev["name"] = sk_name;
	sev["element"] = element_to_string(el);

	// 自身/队友类：直接对自己生效
	if (tt == TARGET_SELF || tt == TARGET_ALLY) {
		_apply_skill_effects(sk, player, player, events);
		sev["hits"] = 0;
		events.push_front(sev);
		_check_finished();
		return events;
	}

	// 攻击类：按范围找目标
	double radius = (stype == SKILL_INTERNAL) ? RT_RANGE_RANGE : RT_MELEE_RANGE;
	Array hit;
	for (int i = 0; i < enemies.size(); ++i) {
		Ref<CangHaiRTUnit> e = enemies[i];
		if (!e.is_valid() || !e->alive) continue;
		Vector2 to = e->position - player->position;
		if (tt == TARGET_SINGLE) {
			// 单体：取朝向锥内最近的一个
			if (to.length() > radius) continue;
			if (to.length() > 0.001 && dir.dot(to.normalized()) < 0.2) continue;
			hit.push_back(e);
			break;
		} else if (tt == TARGET_ALL_ENEMY) {
			// 范围：以自身为圆心的整圈
			if (to.length() > radius) continue;
			hit.push_back(e);
		}
	}

	for (int i = 0; i < hit.size(); ++i) {
		Ref<CangHaiRTUnit> e = hit[i];
		_deal(e, raw, el, events, player->id);
		_apply_skill_effects(sk, player, e, events);
	}
	sev["hits"] = hit.size();
	events.push_front(sev);

	_check_finished();
	return events;
}

Array CangHaiRTSystem::enemy_act(const Ref<CangHaiRTUnit> &p_unit) {
	Array events;
	if (!p_unit.is_valid() || !p_unit->alive || !p_unit->is_actionable()) {
		return events;
	}
	if (!player.is_valid() || !player->alive) {
		return events;
	}

	// 选距离最近的可用招式：内力够、冷却好、有伤害
	Dictionary best;
	double best_score = -1.0;
	for (int i = 0; i < p_unit->skill_ids.size(); ++i) {
		String sid = p_unit->skill_ids[i];
		Dictionary sk;
		if (db.is_valid()) {
			sk = db->get_skill(sid);
		}
		if (sk.is_empty()) continue;
		int64_t mp_cost = sk.has("mp_cost") ? (int64_t)sk["mp_cost"] : 0;
		if (p_unit->mp < mp_cost) continue;
		if (!p_unit->can_use_skill(sid)) continue;
		double power = sk.has("power") ? (double)(int64_t)sk["power"] : 100.0;
		if (power <= 0.0) continue;
		if (power > best_score) {
			best_score = power;
			best = sk;
		}
	}

	Vector2 to_player = player->position - p_unit->position;
	Vector2 dir = to_player.length() > 0.001 ? to_player.normalized() : Vector2(-1, 0);
	p_unit->facing = dir;

	if (best.is_empty()) {
		// 无招式：普攻
		if (!p_unit->try_start_attack()) {
			return events;
		}
		if (to_player.length() <= RT_MELEE_RANGE) {
			int64_t raw = p_unit->get_stat("atk");
			_deal(player, raw, p_unit->element, events, p_unit->id);
		}
		Dictionary sev;
		sev["kind"] = String("skill");
		sev["actor"] = p_unit->id;
		sev["skill"] = String("attack");
		sev["name"] = String(u8"攻击");
		events.push_front(sev);
		return events;
	}

	String sid = best.has("id") ? String(best["id"]) : String();
	int64_t mp_cost = best.has("mp_cost") ? (int64_t)best["mp_cost"] : 0;
	p_unit->mp -= mp_cost;
	double power = best.has("power") ? (double)(int64_t)best["power"] : 100.0;
	p_unit->start_skill_cd(sid, RT_SKILL_COOLDOWN_BASE + power / 260.0);

	Element el = element_from_string(best.has("element") ? String(best["element"]) : String("gang"));
	TargetType tt = target_from_string(best.has("target") ? String(best["target"]) : String("single"));
	int64_t raw = (int64_t)((double)p_unit->get_stat("atk") * power / 100.0);

	Dictionary sev;
	sev["kind"] = String("skill");
	sev["actor"] = p_unit->id;
	sev["skill"] = sid;
	sev["name"] = best.has("name") ? String(best["name"]) : sid;
	sev["element"] = element_to_string(el);

	if (tt == TARGET_ALL_ENEMY) {
		// 敌方看到的"敌人"就是玩家侧
		if (to_player.length() <= RT_RANGE_RANGE) {
			_deal(player, raw, el, events, p_unit->id);
			_apply_skill_effects(best, p_unit, player, events);
			sev["hits"] = 1;
		} else {
			sev["hits"] = 0;
		}
	} else {
		if (to_player.length() <= RT_MELEE_RANGE) {
			_deal(player, raw, el, events, p_unit->id);
			_apply_skill_effects(best, p_unit, player, events);
			sev["hits"] = 1;
		} else {
			sev["hits"] = 0;
		}
	}
	events.push_front(sev);
	return events;
}

bool CangHaiRTSystem::_check_finished() {
	if (finished) {
		return true;
	}
	if (!player.is_valid() || !player->alive) {
		finished = true;
		victory = false;
		return true;
	}
	bool any_alive = false;
	for (int i = 0; i < enemies.size(); ++i) {
		Ref<CangHaiRTUnit> e = enemies[i];
		if (e.is_valid() && e->alive) {
			any_alive = true;
			break;
		}
	}
	if (!any_alive) {
		finished = true;
		victory = true;
		return true;
	}
	return false;
}

Array CangHaiRTSystem::tick(double p_delta, const Dictionary &p_positions) {
	Array events;
	if (finished) {
		return events;
	}
	battle_time += p_delta;

	// 同步位置（GDScript 才是位置的权威，C++ 只做判定）
	if (p_positions.has("player")) {
		if (player.is_valid()) {
			player->position = p_positions["player"];
		}
	}
	if (p_positions.has("enemies")) {
		Dictionary ep = p_positions["enemies"];
		for (int i = 0; i < enemies.size(); ++i) {
			Ref<CangHaiRTUnit> e = enemies[i];
			if (!e.is_valid()) continue;
			if (ep.has(e->id)) {
				e->position = ep[e->id];
			}
		}
	}

	// 玩家 tick
	if (player.is_valid()) {
		Array pev = player->tick(p_delta);
		for (int i = 0; i < pev.size(); ++i) {
			Dictionary d = pev[i];
			if (String(d.get("kind", String())) == "poison_tick") {
				Dictionary ev;
				ev["kind"] = String("damage");
				ev["target"] = player->id;
				ev["amount"] = d.get("damage", 0);
				ev["element"] = String("rou");
				ev["crit"] = false;
				events.push_back(ev);
			} else {
				events.push_back(d);
			}
		}
	}

	// 敌人 tick + AI
	for (int i = 0; i < enemies.size(); ++i) {
		Ref<CangHaiRTUnit> e = enemies[i];
		if (!e.is_valid()) continue;

		Array eev = e->tick(p_delta);
		for (int k = 0; k < eev.size(); ++k) {
			Dictionary d = eev[k];
			if (String(d.get("kind", String())) == "poison_tick") {
				Dictionary ev;
				ev["kind"] = String("damage");
				ev["target"] = e->id;
				ev["amount"] = d.get("damage", 0);
				ev["element"] = String("rou");
				ev["crit"] = false;
				events.push_back(ev);
			} else {
				if (String(d.get("kind", String())) == "died") {
					if (!killed_ids.has(e->id)) {
						killed_ids.push_back(e->id);
					}
				}
				events.push_back(d);
			}
		}

		if (!e->alive) continue;

		// 简单 AI 节奏：距离够近才会出手
		double dist = e->position.distance_to(player.is_valid() ? player->position : Vector2());
		if (dist <= RT_MELEE_RANGE + 20.0) {
			Array aev = enemy_act(e);
			for (int k = 0; k < aev.size(); ++k) {
				events.push_back(aev[k]);
			}
		}
	}

	if (_check_finished()) {
		Dictionary ev;
		ev["kind"] = victory ? String("victory") : String("defeat");
		events.push_back(ev);
	}
	return events;
}

Array CangHaiRTSystem::settle() {
	Array drops;
	if (state == nullptr) {
		return drops;
	}

	// 经验 / 银两
	exp_gained = 0;
	silver_gained = 0;
	for (int i = 0; i < killed_ids.size(); ++i) {
		String eid = killed_ids[i];
		Dictionary ed = db.is_valid() ? db->get_enemy(eid) : Dictionary();
		if (ed.is_empty()) continue;
		exp_gained += ed.has("exp") ? (int64_t)ed["exp"] : 0;
		silver_gained += ed.has("silver") ? (int64_t)ed["silver"] : 0;

		// 掉落
		if (ed.has("drops")) {
			Array ds = ed["drops"];
			for (int k = 0; k < ds.size(); ++k) {
				Dictionary d = ds[k];
				double chance = d.has("chance") ? (double)d["chance"] : 0.0;
				if ((double)UtilityFunctions::randf() <= chance) {
					Dictionary it;
					it["item"] = d.has("item") ? Variant(d["item"]) : Variant(String());
					it["count"] = d.has("count") ? Variant(d["count"]) : Variant(1);
					drops.push_back(it);
				}
			}
		}
	}

	if (exp_gained > 0) {
		state->add_exp(exp_gained);
	}
	if (silver_gained > 0) {
		state->add_silver(silver_gained);
	}
	for (int i = 0; i < drops.size(); ++i) {
		Dictionary it = drops[i];
		state->add_item(String(it.get("item", String())), (int64_t)it.get("count", 1));
	}

	// 玩家血量回写：实时战斗后保留真实剩余血量
	if (player.is_valid()) {
		state->set_hp(player->hp);
		state->set_mp(player->mp);
	}
	return drops;
}

} // namespace godot
