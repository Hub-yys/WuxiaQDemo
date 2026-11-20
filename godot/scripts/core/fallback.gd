# 纯 GDScript 兜底实现：C++ (GDExtension) 尚未构建 / 加载失败时使用。
# 只实现 GDScript 侧真正用到的那部分接口，签名与 docs/API_CONTRACT.md 保持一致。
# 一旦 C++ 可用，本体自动优先使用 CangHai* 类，本文件完全不参与。
extends RefCounted

# =====================================================================
#  数据库
# =====================================================================
class FbDatabase extends RefCounted:
	var skills: Dictionary = {}
	var items: Dictionary = {}
	var enemies: Dictionary = {}
	var npcs: Dictionary = {}
	var quests: Dictionary = {}
	var dialogues: Dictionary = {}
	var loaded := false
	var last_error := ""

	func load_all(base_dir: String = "res://data") -> bool:
		var ok := true
		ok = _load(base_dir + "/skills.json", skills) and ok
		ok = _load(base_dir + "/items.json", items) and ok
		ok = _load(base_dir + "/enemies.json", enemies) and ok
		ok = _load(base_dir + "/npcs.json", npcs) and ok
		ok = _load(base_dir + "/quests.json", quests) and ok
		ok = _load(base_dir + "/dialogues.json", dialogues) and ok
		loaded = ok
		return ok

	func _load(path: String, out: Dictionary) -> bool:
		if not FileAccess.file_exists(path):
			if last_error != "":
				last_error += " | "
			last_error += "缺少 " + path
			return false
		var txt := FileAccess.get_file_as_string(path)
		var j := JSON.new()
		if j.parse(txt) != OK:
			last_error += " | JSON 解析失败 " + path + " @" + str(j.get_error_line())
			return false
		var data: Variant = j.data
		if not (data is Array):
			last_error += " | " + path + " 不是数组"
			return false
		for e in data:
			if e is Dictionary and e.has("id"):
				out[String(e["id"])] = e
		return true

	func is_loaded() -> bool:
		return loaded
	func get_last_error() -> String:
		return last_error
	func get_skill(id: String) -> Dictionary:
		return skills.get(id, {})
	func get_item(id: String) -> Dictionary:
		return items.get(id, {})
	func get_enemy(id: String) -> Dictionary:
		return enemies.get(id, {})
	func get_npc(id: String) -> Dictionary:
		return npcs.get(id, {})
	func get_quest(id: String) -> Dictionary:
		return quests.get(id, {})
	func get_dialogue(id: String) -> Dictionary:
		return dialogues.get(id, {})
	func list_skills() -> Array:
		return skills.keys()
	func list_items() -> Array:
		return items.keys()
	func list_enemies() -> Array:
		return enemies.keys()
	func list_npcs() -> Array:
		return npcs.keys()
	func list_quests() -> Array:
		return quests.keys()
	func get_table_size(table: String) -> int:
		match table:
			"skills": return skills.size()
			"items": return items.size()
			"enemies": return enemies.size()
			"npcs": return npcs.size()
			"quests": return quests.size()
			"dialogues": return dialogues.size()
		return 0

# =====================================================================
#  游戏状态
# =====================================================================
class FbGameState extends Node:
	var hp := 60
	var max_hp := 60
	var mp := 20
	var max_mp := 20
	var silver := 50
	var level := 1
	var exp := 0
	var player_name := "沈青崖"

	var flags: Array = []
	var items: Dictionary = {}

	# --- 属性访问器（C++ 版是 Property，GDScript 直接给字段，用法相同） ---
	func set_flag(flag: String, value: bool) -> void:
		var idx := flags.find(flag)
		if value and idx == -1:
			flags.append(flag)
		elif not value and idx != -1:
			flags.remove_at(idx)

	func get_flag(flag: String) -> bool:
		return flags.has(flag)

	func add_item(id: String, count: int = 1) -> void:
		if count <= 0:
			return
		items[id] = int(items.get(id, 0)) + count

	func get_item_count(id: String) -> int:
		return int(items.get(id, 0))

	func consume_item(id: String, count: int = 1) -> bool:
		var cur := get_item_count(id)
		if cur < count:
			return false
		if cur - count <= 0:
			items.erase(id)
		else:
			items[id] = cur - count
		return true

	func add_silver(amount: int) -> void:
		silver = maxi(0, silver + amount)

	func add_exp(amount: int) -> void:
		exp += amount
		while exp >= level * 100:
			exp -= level * 100
			level += 1
			max_hp += 12
			max_mp += 4
			hp = max_hp
			mp = max_mp

	func heal_all() -> void:
		hp = max_hp
		mp = max_mp

	func to_dict() -> Dictionary:
		return {
			"hp": hp, "max_hp": max_hp, "mp": mp, "max_mp": max_mp,
			"silver": silver, "level": level, "exp": exp,
			"player_name": player_name, "flags": flags.duplicate(),
			"items": items.duplicate(),
		}

	func from_dict(d: Dictionary) -> void:
		hp = int(d.get("hp", hp))
		max_hp = int(d.get("max_hp", max_hp))
		mp = int(d.get("mp", mp))
		max_mp = int(d.get("max_mp", max_mp))
		silver = int(d.get("silver", silver))
		level = int(d.get("level", level))
		exp = int(d.get("exp", exp))
		player_name = String(d.get("player_name", player_name))
		if d.get("flags") is Array:
			flags = (d["flags"] as Array).duplicate()
		if d.get("items") is Dictionary:
			items = (d["items"] as Dictionary).duplicate()

# =====================================================================
#  任务系统
# =====================================================================
class FbQuestSystem extends Node:
	signal quest_accepted(quest_id)
	signal quest_completed(quest_id)
	signal quest_ready(quest_id)
	signal objective_updated(quest_id)

	var db: Object = null
	var gs: Object = null
	# quest_id -> {"state":String, "counts":Array, "goal_met":bool}
	var progress: Dictionary = {}
	var last_message := ""

	func setup(p_db: Object, p_gs: Object) -> void:
		db = p_db
		gs = p_gs

	func is_ready_to_use() -> bool:
		return db != null and gs != null

	func accept_quest(quest_id: String) -> void:
		if db == null:
			return
		var q: Dictionary = db.get_quest(quest_id)
		if q.is_empty():
			last_message = "任务不存在: " + quest_id
			return
		if progress.has(quest_id) and String(progress[quest_id]["state"]) != "inactive":
			return
		var objs: Array = q.get("objectives", [])
		var counts: Array = []
		for i in objs.size():
			counts.append(0)
		progress[quest_id] = {"state": "active", "counts": counts, "goal_met": false}
		last_message = "接受任务：" + String(q.get("name", quest_id))
		quest_accepted.emit(quest_id)

	func get_quest_state(quest_id: String) -> String:
		if not progress.has(quest_id):
			return "inactive"
		return String(progress[quest_id]["state"])

	func report_event(kind: String, target: String, count: int = 1) -> void:
		if db == null:
			return
		for qid in progress.keys():
			if String(progress[qid]["state"]) != "active":
				continue
			var q: Dictionary = db.get_quest(String(qid))
			if q.is_empty():
				continue
			var objs: Array = q.get("objectives", [])
			var counts: Array = progress[qid]["counts"]
			var changed := false
			for i in objs.size():
				var o: Dictionary = objs[i]
				if String(o.get("kind", "")) != kind:
					continue
				if String(o.get("target", "")) != target:
					continue
				var need := int(o.get("count", 1))
				var cur := int(counts[i])
				if cur >= need:
					continue
				counts[i] = mini(need, cur + count)
				changed = true
			progress[qid]["counts"] = counts
			if changed:
				objective_updated.emit(String(qid))
				_check_ready(String(qid), q, progress[qid])

	func complete_quest(quest_id: String) -> void:
		if not progress.has(quest_id):
			# 允许直接完成（剧情脚本可能跳过接取）
			accept_quest(quest_id)
			if not progress.has(quest_id):
				return
		progress[quest_id]["state"] = "completed"
		progress[quest_id]["goal_met"] = true
		var q: Dictionary = db.get_quest(quest_id) if db != null else {}
		var rw: Dictionary = q.get("rewards", {})
		if gs != null and not rw.is_empty():
			if int(rw.get("silver", 0)) > 0:
				gs.add_silver(int(rw["silver"]))
			if int(rw.get("exp", 0)) > 0:
				gs.add_exp(int(rw["exp"]))
			for it in rw.get("items", []):
				gs.add_item(String(it.get("id", "")), int(it.get("count", 1)))
		last_message = "任务完成：" + String(q.get("name", quest_id))
		quest_completed.emit(quest_id)

	func get_active_quests() -> Array:
		var out: Array = []
		for qid in progress.keys():
			var st := String(progress[qid]["state"])
			if st != "active" and st != "ready":
				continue
			var q: Dictionary = db.get_quest(String(qid)) if db != null else {}
			out.append({
				"id": String(qid),
				"name": String(q.get("name", qid)),
				"desc": String(q.get("desc", "")),
				"type": String(q.get("type", "side")),
				"objectives": get_quest_objectives(String(qid)),
			})
		return out

	func get_completed_quest_ids() -> Array:
		var out: Array = []
		for qid in progress.keys():
			if String(progress[qid]["state"]) == "completed":
				out.append(String(qid))
		return out

	func get_quest_objectives(quest_id: String) -> Array:
		var out: Array = []
		if not progress.has(quest_id) or db == null:
			return out
		var q: Dictionary = db.get_quest(quest_id)
		var objs: Array = q.get("objectives", [])
		var counts: Array = progress[quest_id]["counts"]
		for i in objs.size():
			var o: Dictionary = objs[i]
			var need := int(o.get("count", 1))
			var cur := int(counts[i]) if i < counts.size() else 0
			out.append({
				"desc": String(o.get("desc", "")),
				"current": cur,
				"need": need,
				"done": cur >= need,
			})
		return out

	func get_last_message() -> String:
		return last_message

	func _check_ready(qid: String, q: Dictionary, prog: Dictionary) -> void:
		var objs: Array = q.get("objectives", [])
		var counts: Array = prog["counts"]
		for i in objs.size():
			if int(counts[i]) < int((objs[i] as Dictionary).get("count", 1)):
				return
		prog["state"] = "ready"
		quest_ready.emit(qid)

	func to_dict() -> Dictionary:
		return progress.duplicate(true)

	func from_dict(d: Dictionary) -> void:
		progress = d.duplicate(true)

# =====================================================================
#  对话推进器
# =====================================================================
class FbDialogueRunner extends Node:
	signal dialogue_started(dialogue_id)
	signal line_shown(line)
	signal action_triggered(action)
	signal choices_shown(choices)
	signal dialogue_finished(dialogue_id)

	var db: Object = null
	var current_id := ""
	var lines: Array = []
	var idx := 0
	var finished := true
	var waiting_choice := false
	var pending_actions: Array = []

	func setup(p_db: Object) -> void:
		db = p_db

	func load_dialogue(dialogue_id: String) -> void:
		if db == null:
			push_warning("[FbDialogueRunner] 无数据库")
			return
		var d: Dictionary = db.get_dialogue(dialogue_id)
		if d.is_empty():
			push_warning("[FbDialogueRunner] 对话不存在: " + dialogue_id)
			finished = true
			dialogue_finished.emit(dialogue_id)
			return
		current_id = dialogue_id
		lines = d.get("lines", [])
		idx = 0
		finished = false
		pending_actions.clear()
		dialogue_started.emit(dialogue_id)
		_emit_current()

	func _emit_current() -> void:
		if finished or idx >= lines.size():
			_finish()
			return
		var line: Dictionary = lines[idx]
		if line.has("choice"):
			waiting_choice = true
			choices_shown.emit(line["choice"])
			line_shown.emit({"choices": line["choice"], "kind": "choice"})
			return
		waiting_choice = false
		if line.has("action"):
			pending_actions.append(String(line["action"]))
			action_triggered.emit(String(line["action"]))
		var payload := {
			"speaker": String(line.get("speaker", "")),
			"text": String(line.get("text", "")),
			"portrait": String(line.get("portrait", "")),
			"choices": [],
			"kind": "line",
		}
		line_shown.emit(payload)
		# 纯动作行（无文本无说话人）自动推进
		if String(line.get("text", "")) == "" and String(line.get("speaker", "")) == "":
			advance()

	func get_current() -> Dictionary:
		if finished or idx >= lines.size():
			return {}
		var line: Dictionary = lines[idx]
		return {
			"speaker": String(line.get("speaker", "")),
			"text": String(line.get("text", "")),
			"portrait": String(line.get("portrait", "")),
			"choices": line.get("choice", []),
		}

	func advance() -> void:
		if finished:
			return
		if idx < lines.size() and (lines[idx] as Dictionary).has("choice"):
			return  # 等玩家选
		idx += 1
		_emit_current()

	func choose(index: int) -> void:
		if finished or idx >= lines.size():
			return
		var line: Dictionary = lines[idx]
		if not line.has("choice"):
			return
		var choices: Array = line["choice"]
		if index < 0 or index >= choices.size():
			return
		var nxt := String((choices[index] as Dictionary).get("next", ""))
		idx += 1
		if nxt == "":
			# 空 next = 结束
			_finish()
			return
		if db != null:
			var d: Dictionary = db.get_dialogue(nxt)
			if not d.is_empty():
				current_id = nxt
				lines = d.get("lines", [])
				idx = 0
				dialogue_started.emit(nxt)
				_emit_current()
				return
		# 找不到就继续当前段
		_emit_current()

	func is_finished() -> bool:
		return finished

	func get_current_dialogue_id() -> String:
		return current_id

	func take_pending_actions() -> Array:
		var a := pending_actions.duplicate()
		pending_actions.clear()
		return a

	func _finish() -> void:
		if finished:
			return
		finished = true
		dialogue_finished.emit(current_id)


# =====================================================================
#  战斗单位
# =====================================================================
class FbUnit extends RefCounted:
	var id := ""
	var display_name := ""
	var is_player := false
	var is_alive := true
	var hp := 40
	var max_hp := 40
	var mp := 0
	var max_mp := 0
	var atk := 10
	var def := 3
	var spd := 100
	var gauge := 0.0
	var statuses: Array = []
	var sprite := ""
	var portrait := ""
	var skills: Array = []
	var exp_reward := 10
	var silver_reward := 2

	func get_skills() -> Array:
		return skills

	func take_damage(amount: int) -> int:
		var real: int = mini(amount, hp)
		hp = maxi(0, hp - amount)
		if hp <= 0:
			is_alive = false
		return real

	func heal(amount: int) -> int:
		var real: int = mini(amount, max_hp - hp)
		hp = mini(max_hp, hp + amount)
		return maxi(0, real)

	func apply_status(kind: String, stat: String, value: int, turns: int) -> void:
		statuses.append({"kind": kind, "stat": stat, "value": value, "turns": turns})

	func tick_statuses() -> void:
		for i in range(statuses.size() - 1, -1, -1):
			var s: Dictionary = statuses[i]
			var t := int(s.get("turns", 1)) - 1
			if t <= 0:
				statuses.remove_at(i)
			else:
				s["turns"] = t


# =====================================================================
#  战斗系统（简化版 ATB：只有外功物理伤害，够跑通剧情）
# =====================================================================
class FbBattleSystem extends Node:
	signal battle_started()
	signal turn_ready(unit_id)
	signal action_performed(actor_id, skill_id, targets)
	signal unit_damaged(unit_id, damage, element)
	signal unit_died(unit_id)
	signal battle_finished(victory, result)

	const GAUGE_FULL := 1000.0

	var allies: Array = []
	var enemies: Array = []
	var db: Object = null
	var gs: Object = null
	var log_lines: Array = []
	var finished := false
	var started := false
	var result: Dictionary = {}
	var auto_apply_result := true
	var turn_count := 0

	var _waiting := false
	var _actor = null
	var _pending_skill := ""
	var _pending_target := ""

	func setup(party_ids: Array, enemy_ids: Array, p_db: Object, p_gs: Object) -> void:
		db = p_db
		gs = p_gs
		allies.clear()
		enemies.clear()

		for pid in party_ids:
			var u := FbUnit.new()
			u.id = String(pid)
			u.is_player = true
			u.display_name = "沈青崖"
			u.sprite = "res://assets/char/player_shenqingya.png"
			if gs != null:
				u.max_hp = int(gs.max_hp)
				u.hp = int(gs.hp)
				u.max_mp = int(gs.max_mp)
				u.mp = int(gs.mp)
				u.atk = 8 + int(gs.level) * 3
				u.def = 4 + int(gs.level)
				u.spd = 100 + int(gs.level) * 4
			u.skills = ["liuyun_zhan", "po_feng_jue", "qinggong_shanbu", "zhi_xue_jue"]
			allies.append(u)

		for eid in enemy_ids:
			var data: Dictionary = db.get_enemy(String(eid)) if db != null else {}
			var u2 := FbUnit.new()
			u2.id = String(eid) + "_" + str(enemies.size())
			u2.display_name = String(data.get("name", eid))
			u2.is_player = false
			u2.max_hp = int(data.get("hp", 40))
			u2.hp = u2.max_hp
			u2.max_mp = int(data.get("mp", 0))
			u2.mp = u2.max_mp
			u2.atk = int(data.get("atk", 10))
			u2.def = int(data.get("def", 3))
			u2.spd = int(data.get("spd", 95))
			u2.exp_reward = int(data.get("exp", 10))
			u2.silver_reward = int(data.get("silver", 2))
			u2.sprite = String(data.get("sprite", ""))
			enemies.append(u2)

	func start() -> void:
		started = true
		battle_started.emit()
		_log("两方对峙，杀气渐起。")

	func get_allies() -> Array:
		return allies

	func get_enemies() -> Array:
		return enemies

	func get_all_units() -> Array:
		var a: Array = []
		a.append_array(allies)
		a.append_array(enemies)
		return a

	func is_finished() -> bool:
		return finished

	func get_result() -> Dictionary:
		return result

	func get_battle_log() -> Array:
		return log_lines

	func get_turn_count() -> int:
		return turn_count

	func get_phase() -> String:
		return "finished" if finished else ("player_input" if _waiting else "ticking")

	func is_waiting_player_input() -> bool:
		return _waiting

	func get_actor():
		return _actor

	func get_ready_units() -> Array:
		var a: Array = []
		for u in get_all_units():
			if bool(u.is_alive) and float(u.gauge) >= GAUGE_FULL:
				a.append(u)
		return a

	func get_actor_skills() -> Array:
		var out: Array = []
		if _actor == null:
			return out
		for sid in _actor.skills:
			var d: Dictionary = db.get_skill(String(sid)) if db != null else {}
			var icon := "res://assets/ui/skill_%s.png" % String(sid)
			out.append({
				"id": String(sid),
				"name": String(d.get("name", sid)),
				"desc": String(d.get("desc", "")),
				"type": String(d.get("type", "external")),
				"element": String(d.get("element", "gang")),
				"power": int(d.get("power", 100)),
				"mp_cost": int(d.get("mp_cost", 0)),
				"target": String(d.get("target", "single")),
				"gauge_back": int(d.get("gauge_back", 0)),
				"usable": int(d.get("mp_cost", 0)) <= int(_actor.mp),
				"icon": icon,
				"anim": String(d.get("anim", "")),
			})
		return out

	func get_valid_targets() -> Array:
		if _actor == null:
			return allies
		return enemies if _actor.is_player else allies

	func tick(delta: float) -> void:
		if finished or not started:
			return
		for u in get_all_units():
			if not bool(u.is_alive):
				continue
			u.gauge = minf(GAUGE_FULL, float(u.gauge) + float(u.spd) * delta * 1.6)

		if _waiting:
			return

		# 找行动条满的单位
		for u in get_all_units():
			if not bool(u.is_alive):
				continue
			if float(u.gauge) < GAUGE_FULL:
				continue
			_actor = u
			if bool(u.is_player):
				_waiting = true
				turn_ready.emit(String(u.id))
				return
			# 敌人 AI：直接打我方
			_enemy_act(u)

	func select_skill(skill_id: String) -> void:
		_pending_skill = skill_id

	func select_target(unit_id: String) -> void:
		_pending_target = unit_id

	func confirm_action() -> void:
		if _actor == null:
			return
		var targets: Array = []
		if _pending_target != "":
			for u in get_all_units():
				if String(u.id) == _pending_target and bool(u.is_alive):
					targets.append(u)
		if targets.is_empty():
			for u in get_valid_targets():
				if bool(u.is_alive):
					targets.append(u)
					break

		var sd: Dictionary = db.get_skill(_pending_skill) if db != null else {}
		var cost := int(sd.get("mp_cost", 0))
		if cost > 0:
			_actor.mp = maxi(0, int(_actor.mp) - cost)

		_execute(_actor, _pending_skill, targets)
		_pending_skill = ""
		_pending_target = ""
		_actor = null
		_waiting = false

	func cancel_action() -> void:
		_pending_skill = ""
		_pending_target = ""

	func _enemy_act(u) -> void:
		var targets: Array = []
		for a in allies:
			if bool(a.is_alive):
				targets.append(a)
				break
		_execute(u, "", targets)

	func _execute(actor, skill_id: String, targets: Array) -> void:
		turn_count += 1
		var sd: Dictionary = db.get_skill(skill_id) if db != null and skill_id != "" else {}
		var power := int(sd.get("power", 100))
		var sn := String(sd.get("name", "攻击"))

		action_performed.emit(String(actor.id), skill_id, targets)
		_log("%s 使出「%s」。" % [String(actor.display_name), sn])

		for t in targets:
			var base := float(actor.atk) * float(power) / 100.0 - float(t.def) * 0.6
			var dmg: int = maxi(1, int(base * randf_range(0.9, 1.1)))
			var real: int = t.take_damage(dmg)
			unit_damaged.emit(String(t.id), real, String(sd.get("element", "gang")))
			_log("%s 受到 %d 点伤害。" % [String(t.display_name), real])
			if not bool(t.is_alive):
				unit_died.emit(String(t.id))
				_log("%s 倒下了。" % String(t.display_name))

		actor.gauge = 0.0
		_check_end()

	func _check_end() -> void:
		var ally_alive := false
		for a in allies:
			if bool(a.is_alive):
				ally_alive = true
		var enemy_alive := false
		for e in enemies:
			if bool(e.is_alive):
				enemy_alive = true

		if ally_alive and enemy_alive:
			return

		finished = true
		_waiting = false
		var victory := ally_alive and not enemy_alive

		var exp := 0
		var silver := 0
		var drops: Array = []
		var killed: Array = []
		if victory:
			for e in enemies:
				exp += int(e.exp_reward)
				silver += int(e.silver_reward)
				killed.append(String(e.id).split("_")[0])
			# 包一层掉落：给点药
			if randf() < 0.5:
				drops.append({"id": "jine_yao", "count": 1})

		result = {
			"victory": victory, "exp": exp, "silver": silver,
			"drops": drops, "killed": killed, "log": log_lines.duplicate(),
		}

		# 与 C++ 一致：自己写回 GameState
		if auto_apply_result and gs != null:
			if victory:
				if exp > 0:
					gs.add_exp(exp)
				if silver > 0:
					gs.add_silver(silver)
				for d in drops:
					gs.add_item(String(d.get("id", "")), int(d.get("count", 1)))
				gs.set_hp(maxi(1, int(allies[0].hp)))
				gs.set_mp(int(allies[0].mp))
			else:
				gs.set_hp(1)
				gs.set_mp(int(allies[0].mp))

		battle_finished.emit(victory, result)

	func _log(s: String) -> void:
		log_lines.append(s)
		if log_lines.size() > 60:
			log_lines.pop_front()

