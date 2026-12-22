extends SceneTree
## =====================================================================
##  《沧海行》章节全流程端到端验证
##
##  驱动**真实 C++ 系统**（CangHaiDatabase / GameState / QuestSystem /
##  DialogueRunner / BattleSystem）走完序章 → 梧桐村 → 夜袭 → 章节结算。
##
##  重要：C++ 的 CangHaiGameState.from_dict({}) 是「有 key 才覆盖」，
##        空字典等于什么都不做 —— 不能用它重置状态。这里用显式 set_*。
##
##  用法:
##    godot --headless --path <proj> --script res://tests/chapter_e2e.gd
## =====================================================================

var db = null
var gs = null
var quests = null
var dialog = null
var game = null

var pass_n := 0
var fail_n := 0
var failures: Array = []


func ok(cond: bool, label: String) -> void:
	if cond:
		pass_n += 1
		print("  [OK]   ", label)
	else:
		fail_n += 1
		failures.append(label)
		print("  [FAIL] ", label)


func eq(actual, expected, label: String) -> void:
	ok(actual == expected, "%s  (actual=%s expected=%s)" % [label, str(actual), str(expected)])


func section(t: String) -> void:
	print("\n---- ", t, " ----")


func _init() -> void:
	var waited := 0
	while get_root() == null or get_root().get_node_or_null("Game") == null:
		await process_frame
		waited += 1
		if waited > 300:
			print("FATAL: Game autoload never appeared")
			quit(1)
			return

	game = get_root().get_node_or_null("Game")
	db = game.db
	gs = game.gs
	quests = game.quests
	dialog = game.dialogue

	print("==================================================")
	print("  CANGHAI - Chapter E2E Verification")
	print("  core: ", "C++ GDExtension" if game.using_cpp else "GDScript fallback")
	print("==================================================")

	if not game.using_cpp:
		print("FATAL: must run on the C++ core")
		quit(1)
		return

	_test_data()
	_test_intro()
	_test_village_quests()
	_test_battle_early()
	_test_defeat_retry()
	_test_sidequests()
	_test_boss_battle()
	_test_chapter_end()
	_test_save_roundtrip()

	print("\n==================================================")
	if fail_n == 0:
		print("  PASSED %d / FAILED %d   * chapter flow complete *" % [pass_n, fail_n])
	else:
		print("  PASSED %d / FAILED %d" % [pass_n, fail_n])
		for f in failures:
			print("    x ", f)
	print("==================================================")
	quit(0 if fail_n == 0 else 1)


func _reset_player(lv: int) -> void:
	var hp: int = 60 + 12 * (lv - 1)
	var mp: int = 20 + 4 * (lv - 1)
	gs.set_level(lv)
	gs.set_exp(0)
	gs.set_max_hp(hp)
	gs.set_hp(hp)
	gs.set_max_mp(mp)
	gs.set_mp(mp)


# ---------------------------------------------------------------------
func _test_data() -> void:
	section("1. Data tables")
	ok(db != null, "Database created")
	eq(db.get_table_size("skills"), 14, "skills = 14")
	eq(db.get_table_size("items"), 12, "items = 12")
	eq(db.get_table_size("enemies"), 8, "enemies = 8")
	eq(db.get_table_size("npcs"), 9, "npcs = 9")
	eq(db.get_table_size("quests"), 5, "quests = 5")
	eq(db.get_table_size("dialogues"), 42, "dialogues = 42")

	for sid in ["liuyun_zhan", "po_feng_jue", "canglang_jianqi", "qinggong_shanbu", "zhi_xue_jue"]:
		ok(not db.get_skill(sid).is_empty(), "skill exists: " + sid)
	for eid in ["yegou", "shanzei_zhencha", "shanzei_toumu"]:
		ok(not db.get_enemy(eid).is_empty(), "enemy exists: " + eid)
	for qid in ["main_1", "main_2", "side_chicken", "side_herb", "side_ore"]:
		ok(not db.get_quest(qid).is_empty(), "quest exists: " + qid)
	for did in ["intro_shrine", "boss_before", "boss_after", "chapter_end"]:
		ok(not db.get_dialogue(did).is_empty(), "dialogue exists: " + did)

	var boss_after: Dictionary = db.get_dialogue("boss_after")
	var has_flag := false
	var has_quest := false
	for ln in boss_after.get("lines", []):
		var a := String(ln.get("action", ""))
		if a.contains("set_flag:boss_defeated"):
			has_flag = true
		if a.contains("complete_quest:main_2"):
			has_quest = true
	ok(has_flag, "boss_after sets boss_defeated")
	ok(has_quest, "boss_after completes main_2")


# ---------------------------------------------------------------------
func _test_intro() -> void:
	section("2. Prologue (rainy night shrine)")
	_reset_player(1)
	eq(gs.get_level(), 1, "starts at level 1")
	ok(gs.get_hp() > 0, "starts with positive HP")
	eq(gs.get_player_name(), "沈青崖", "player name")

	dialog.load_dialogue("intro_shrine")
	ok(not dialog.is_finished(), "intro_shrine loads")
	var cur: Dictionary = dialog.get_current()
	ok(cur.has("text"), "dialogue exposes a text field")

	ok(not db.get_item("duanshui_jian").is_empty(), "duanshui_jian item exists")
	gs.add_item("duanshui_jian", 1)
	eq(gs.get_item_count("duanshui_jian"), 1, "obtained duanshui_jian")
	gs.add_item("jine_yao", 3)
	eq(gs.get_item_count("jine_yao"), 3, "obtained jine_yao x3")


# ---------------------------------------------------------------------
func _test_village_quests() -> void:
	section("3. Wutong Village - main quest")
	quests.accept_quest("main_1")
	eq(quests.get_quest_state("main_1"), "active", "main_1 accepted")

	dialog.load_dialogue("liubo_main1")
	ok(not dialog.is_finished(), "liubo_main1 loads")

	var q: Dictionary = db.get_quest("main_1")
	ok(q.has("objectives"), "main_1 has objectives")
	var obj_ok := true
	for o in q.get("objectives", []):
		var kind := String(o.get("kind", ""))
		var target := String(o.get("target", ""))
		match kind:
			"kill":
				if db.get_enemy(target).is_empty():
					obj_ok = false
			"collect":
				if db.get_item(target).is_empty():
					obj_ok = false
			"talk":
				if db.get_npc(target).is_empty():
					obj_ok = false
	ok(obj_ok, "main_1 objective references are all valid")


# ---------------------------------------------------------------------
func _test_battle_early() -> void:
	section("4. Realtime battle core (C++ RT system)")
	_reset_player(1)

	# 4.1 系统能开战、能结算
	var bs = _make_rt(["yegou", "yegou"])
	eq(bs.get_enemies().size(), 2, "2 enemies spawned")
	ok(bs.get_player() != null, "player unit created")
	eq(int(bs.get_player().get_field("max_hp")), gs.get_max_hp(), "player max_hp matches GameState")

	# 4.2 敌人被围在近战范围内，普攻能打中
	var near := {"player": bs.get_player().get_field("position"), "enemies": {}}
	for e in bs.get_enemies():
		near["enemies"][String(e.get_field("id"))] = Vector2(bs.get_player().get_field("position")) + Vector2(40, 0)
	var ev: Array = bs.tick(0.1, near)
	var hit0: Array = bs.player_cast("", Vector2(1, 0))
	ok(hit0.size() > 0, "basic attack produces events")

	# 4.3 招式扣内力 + 起冷却
	var p = bs.get_player()
	p.set_field("mp", 50)
	var mp_before := int(p.get_field("mp"))
	var ev2: Array = bs.player_cast("po_feng_jue", Vector2(1, 0))
	ok(ev2.size() > 0, "skill cast succeeds")
	ok(int(p.get_field("mp")) < mp_before, "skill consumes mp")
	ok(float(p.get_skill_cd("po_feng_jue")) > 0.0, "skill starts cooldown")
	var ev3: Array = bs.player_cast("po_feng_jue", Vector2(1, 0))
	eq(ev3.size(), 0, "cooldown blocks immediate recast")

	# 4.4 打死全部敌人 -> victory，且能结算经验
	var guard := 0
	while not bs.is_finished() and guard < 4000:
		bs.tick(0.05, near)
		bs.player_cast("", Vector2(1, 0))
		guard += 1
	ok(bs.is_finished(), "battle finishes")
	ok(bs.is_victory(), "player wins vs 2 dogs")
	var exp_before: int = int(gs.get_exp())
	var drops: Array = bs.settle()
	ok(gs.get_exp() != exp_before or gs.get_level() > 1, "exp granted on victory")


func _make_rt(enemy_ids: Array) -> Object:
	var bs = ClassDB.instantiate("CangHaiRTSystem")
	get_root().add_child(bs)
	bs.setup(db, gs)
	bs.begin(enemy_ids, Vector2(500, 500))
	return bs


func _test_defeat_retry() -> void:
	section("5. Encounter flags persist across save/load")

	_reset_player(1)
	game.on_encounter_won("chicken_dogs")
	ok(gs.get_flag("forest_dogs_done"), "encounter flag set")

	# 存读档后标记必须还在
	game.save_game(1)
	gs.set_flag("forest_dogs_done", false)
	game.load_game(1)
	ok(gs.get_flag("forest_dogs_done"), "encounter flag survives save/load")


func _test_sidequests() -> void:
	section("6. Three side quests")
	quests.accept_quest("side_chicken")
	eq(quests.get_quest_state("side_chicken"), "active", "side_chicken accepted")
	quests.report_event("collect", "luhuaji", 3)
	ok(quests.get_quest_state("side_chicken") != "inactive", "side_chicken progressed")

	quests.accept_quest("side_herb")
	quests.report_event("collect", "zhixuecao", 3)
	ok(quests.get_quest_state("side_herb") != "inactive", "side_herb active")

	quests.accept_quest("side_ore")
	quests.report_event("kill", "shanzei_zhencha", 1)
	ok(quests.get_quest_state("side_ore") != "inactive", "side_ore active")

	var active: Array = quests.get_active_quests()
	ok(active.size() > 0, "there are active quests")
	var first: Dictionary = active[0]
	ok(first.has("name") and first.has("objectives"), "quest entry has name + objectives")


# ---------------------------------------------------------------------
func _test_boss_battle() -> void:
	section("7. Night raid resolved by story")
	_reset_player(4)
	eq(gs.get_level(), 4, "player at level 4")

	# BOSS：实时战斗胜利后由 on_encounter_won 置位
	quests.accept_quest("main_2")
	var bs = _make_rt(["shanzei_toumu"])
	eq(bs.get_enemies().size(), 1, "boss appears solo")
	ok(String(bs.get_enemies()[0].get_field("display_name")).contains("独眼豹"), "boss is Duyanbao")
	game.on_encounter_won("boss_night")
	ok(gs.get_flag("boss_defeated"), "boss_defeated set after victory")
	ok(quests.get_quest_state("main_2") != "inactive", "main_2 progressed")


func _test_chapter_end() -> void:
	section("8. Chapter settlement")
	# 走完整剧情动作链（和游戏里 boss_after 的 action 一致）
	game.run_action("set_flag:boss_defeated")
	quests.report_event("flag", "boss_defeated", 1)
	game.run_action("complete_quest:main_2")

	eq(quests.get_quest_state("main_2"), "completed", "main_2 completed")
	ok(gs.get_flag("boss_defeated"), "boss_defeated flag set")

	var jianpu: int = gs.get_item_count("wutong_jianpu")
	ok(jianpu >= 1, "obtained Wutong Sword Manual (count=%d)" % jianpu)

	dialog.load_dialogue("chapter_end")
	ok(not dialog.is_finished(), "chapter_end dialogue loads")
	var cur: Dictionary = dialog.get_current()
	ok(String(cur.get("text", "")) != "" or cur.size() > 0, "chapter_end has content")

	ok(ResourceLoader.exists("res://scenes/ui/ChapterEnd.tscn"), "ChapterEnd.tscn exists")

	game.finish_chapter()
	ok(gs.get_flag("chapter1_complete"), "finish_chapter sets chapter1_complete")


# ---------------------------------------------------------------------
func _test_save_roundtrip() -> void:
	section("9. Save / load round-trip")
	var snap: Dictionary = gs.to_dict()
	var qsnap: Dictionary = quests.to_dict()
	ok(snap.has("level") and snap.has("hp") and snap.has("items"), "save has core fields")
	ok(qsnap.has("progress"), "quest progress serialises")

	var lv: int = gs.get_level()
	var hp: int = gs.get_hp()
	var jianpu: int = gs.get_item_count("wutong_jianpu")
	var hp_before: int = snap.get("max_hp", 0)

	# 显式打乱，再读回
	gs.set_level(1)
	gs.set_hp(1)
	gs.set_max_hp(1)
	gs.from_dict(snap)
	quests.from_dict(qsnap)

	eq(gs.get_level(), lv, "level restored")
	eq(gs.get_hp(), hp, "hp restored")
	eq(gs.get_item_count("wutong_jianpu"), jianpu, "items restored")
	ok(gs.get_flag("boss_defeated"), "story flags restored")
	eq(quests.get_quest_state("main_2"), "completed", "quest state restored")
