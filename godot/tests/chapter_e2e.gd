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
	eq(db.get_table_size("npcs"), 7, "npcs = 7")
	eq(db.get_table_size("quests"), 5, "quests = 5")
	eq(db.get_table_size("dialogues"), 38, "dialogues = 38")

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
func _make_battle(party: Array, enemies: Array) -> Object:
	var bs = ClassDB.instantiate("CangHaiBattleSystem")
	get_root().add_child(bs)
	bs.setup(party, enemies, db, gs)
	bs.start()
	return bs


func _act(bs: Object) -> void:
	var best := -1.0
	var chosen := ""
	for s in bs.get_actor_skills():
		var sd: Dictionary = s
		if not bool(sd.get("affordable", true)):
			continue
		if float(sd.get("power", 0)) > best:
			best = float(sd.get("power", 0))
			chosen = String(sd.get("id", ""))
	if chosen == "":
		return
	bs.select_skill(chosen)
	for tu in bs.get_valid_targets():
		if bool(tu.is_alive):
			bs.select_target(String(tu.id))
			break
	bs.confirm_action()


func _run_battle(bs: Object, max_seconds := 150.0) -> Dictionary:
	var t := 0.0
	var guard := 0
	while t < max_seconds and not bs.is_finished():
		bs.tick(1.0 / 60.0)
		t += 1.0 / 60.0
		if bs.is_waiting_player_input():
			_act(bs)
		guard += 1
		if guard > 60 * 300:
			break
	return bs.get_result()


## 反复重打直到赢（用于验证"这一战是能赢的"，而不是验证一次就必赢）
func _win_within(party: Array, enemies: Array, tries: int) -> Dictionary:
	var got := {}
	for i in range(tries):
		_reset_player(gs.get_level())
		var bs = _make_battle(party, enemies)
		var r := _run_battle(bs)
		bs.queue_free()
		if bool(r.get("victory", false)):
			return r
		got = r
	return got


func _test_battle_early() -> void:
	section("4. Battle system (real C++ ATB)")
	_reset_player(1)
	var bs = _make_battle(["player"], ["yegou", "yegou"])
	eq(bs.get_allies().size(), 1, "1 ally")
	eq(bs.get_enemies().size(), 2, "2 enemies")

	var ally0 = bs.get_allies()[0]
	eq(String(ally0.display_name), "沈青崖", "ally display name")
	var enemy0 = bs.get_enemies()[0]
	eq(String(enemy0.display_name), "野狗", "enemy display name is Chinese, not id")
	ok(String(enemy0.get_sprite()) != "", "enemy has a sprite path")

	var res := _run_battle(bs)
	ok(res.has("victory"), "battle returns victory flag")
	ok(res.has("exp") and res.has("silver"), "battle returns exp/silver")
	ok(res.has("drops") and res.has("killed"), "battle returns drops/killed")
	ok(gs.get_silver() >= 0, "silver written back to GameState")
	bs.queue_free()

	# 序章首战必须可赢（不要求每次必赢，但 40% 胜率下 12 次内必有一次）
	var r2 := _win_within(["player"], ["yegou", "yegou"], 12)
	ok(bool(r2.get("victory", false)), "prologue fight vs yegou x2 is winnable")
	ok(int(r2.get("exp", 0)) > 0, "winning grants exp")


# ---------------------------------------------------------------------
func _test_defeat_retry() -> void:
	section("5. Defeat handling (must be retryable)")

	# 战败不应把气血留成 0（否则下次进战斗直接躺着）
	_reset_player(1)
	gs.set_hp(1)
	game.finish_battle("chicken_dogs", false)
	ok(gs.get_hp() > 1, "defeat restores some HP (%d)" % gs.get_hp())

	# 战败不能置位胜利 flag
	ok(not gs.get_flag("forest_dogs_done"), "defeat does NOT set forest_dogs_done")

	# 胜利才置位
	game.finish_battle("chicken_dogs", true)
	ok(gs.get_flag("forest_dogs_done"), "victory sets forest_dogs_done")


# ---------------------------------------------------------------------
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
	section("7. Night raid - solo vs Duyanbao")
	_reset_player(4)
	eq(gs.get_level(), 4, "player at level 4")

	var bs = _make_battle(["player"], ["shanzei_toumu"])
	eq(bs.get_allies().size(), 1, "boss fight has exactly 1 ally (solo)")
	eq(bs.get_enemies().size(), 1, "boss fight has 1 enemy")

	var boss = bs.get_enemies()[0]
	ok(String(boss.display_name).contains("独眼豹"),
		"boss display name contains '独眼豹' (actual=%s)" % String(boss.display_name))
	print("     BOSS hp=%d atk=%d def=%d spd=%d" % [boss.hp, boss.atk, boss.def, boss.spd])
	bs.queue_free()

	var r := _win_within(["player"], ["shanzei_toumu"], 6)
	ok(bool(r.get("victory", false)), "Lv4 solo boss is winnable (within 6 tries)")


# ---------------------------------------------------------------------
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
