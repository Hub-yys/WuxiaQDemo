extends Node
## 《沧海行》全局单例（autoload 名 `Game`）
## 职责：加载数据库 / 持有 GameState·QuestSystem·DialogueRunner / 场景切换 / 存档 / 剧情动作执行。
##
## 重要：C++ (GDExtension) 类一律用 ClassDB.class_exists + ClassDB.instantiate 间接引用，
##       绝不在脚本里直接写 `CangHaiXxx.new()`。
##       原因：DLL 缺失时 GDScript 在**编译期**就会报 "Identifier not found"，整个脚本废掉；
##       用 ClassDB 则只是运行时返回 null，可以优雅降级到 fallback.gd 的纯 GDScript 实现。

const Fb = preload("res://scripts/core/fallback.gd")
const Util = preload("res://scripts/core/util.gd")
const SAVE_FMT := "user://canghai_save_%d.json"

signal quest_updated()                       # 任务有变化（HUD/日志刷新）
signal notify(text: String)                  # 顶部飘字提示
signal chapter_end_requested()               # 章节结算

# --- 系统对象（C++ 或 fallback，接口一致） ---
var db: Object = null
var gs: Object = null
var quests: Object = null
var dialogue: Object = null

var using_cpp := false
var data_ok := false
var db_error := ""

# --- 世界流转 ---
var next_spawn: String = ""        # 下一个场景的出生点名（village 等场景读取）
var current_scene_key: String = "" # "title" / "village" / "forest" / "shrine" / "chapter_end"
var player_name: String = "沈青崖"

# --- 设置（语言/窗口模式/音量），持久化到 user://settings.cfg ---
const SETTINGS_PATH := "user://settings.cfg"
var settings: Dictionary = {
	"lang": "zh",
	"window_mode": "windowed",
	"volume": 1.0,
}

var _fade_layer: CanvasLayer
var _fade: ColorRect
var _toast_layer: CanvasLayer
var _postfx: CanvasLayer
var _switch_lock := false


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	randomize()
	load_settings()
	_apply_golden_window()
	_build_postfx()
	_build_fade()
	_build_toast()
	_init_systems()


func load_settings() -> void:
	var f := FileAccess.open(SETTINGS_PATH, FileAccess.READ)
	if f == null:
		return
	var txt := f.get_as_text()
	f.close()
	var j := JSON.new()
	if j.parse(txt) != OK:
		return
	if j.data is Dictionary:
		for k in (j.data as Dictionary).keys():
			settings[k] = (j.data as Dictionary)[k]


func save_settings() -> void:
	var f := FileAccess.open(SETTINGS_PATH, FileAccess.WRITE)
	if f == null:
		return
	f.store_string(JSON.stringify(settings, "\t"))
	f.close()


func set_setting(key: String, value: Variant) -> void:
	settings[key] = value
	save_settings()


## DesignGoldenUI：窗口默认尺寸必须由公式算出（见 core/golden_geometry.gd），
## 禁止在 project.godot 或任何地方写死外框尺寸。
func _apply_golden_window() -> void:
	var gg = load("res://scripts/core/golden_geometry.gd")
	if gg == null:
		push_warning("[Game] 缺少 golden_geometry.gd，窗口保持 project.godot 默认")
		return
	# 设置里存过窗口模式的话，按存档来；否则窗口化 + 黄金框
	var fullscreen := false
	if settings.has("window_mode"):
		fullscreen = String(settings["window_mode"]) == "fullscreen"
	if fullscreen:
		gg.set_display_mode(true)
	else:
		gg.apply_window_geometry(true)


# =====================================================================
#  系统初始化
# =====================================================================
func _init_systems() -> void:
	using_cpp = ClassDB.class_exists("CangHaiDatabase") and ClassDB.class_exists("CangHaiGameState")

	# --- 数据库 ---
	if ClassDB.class_exists("CangHaiDatabase"):
		db = ClassDB.instantiate("CangHaiDatabase")
	else:
		db = Fb.FbDatabase.new()

	if db != null:
		data_ok = bool(db.load_all("res://data"))
		if not data_ok:
			db_error = String(db.get_last_error()) if db.has_method("get_last_error") else "未知错误"
			push_warning("[Game] 数据加载不完整: " + db_error)
		else:
			print("[Game] 数据加载完成 (table sizes: skills=%d items=%d npcs=%d quests=%d dialogues=%d)" % [
				db.get_table_size("skills"), db.get_table_size("items"),
				db.get_table_size("npcs"), db.get_table_size("quests"),
				db.get_table_size("dialogues")])
	else:
		push_error("[Game] 数据库无法创建")

	# --- 游戏状态（Node，必须挂到树上）---
	if ClassDB.class_exists("CangHaiGameState"):
		gs = ClassDB.instantiate("CangHaiGameState")
	else:
		gs = Fb.FbGameState.new()
	if gs != null:
		gs.name = "GameState"
		add_child(gs)

	# --- 任务系统 ---
	if ClassDB.class_exists("CangHaiQuestSystem"):
		quests = ClassDB.instantiate("CangHaiQuestSystem")
	else:
		quests = Fb.FbQuestSystem.new()
	if quests != null:
		quests.name = "QuestSystem"
		add_child(quests)
		if quests.has_method("setup"):
			quests.setup(db, gs)
		_connect_quest_signals()

	# --- 对话推进器 ---
	if ClassDB.class_exists("CangHaiDialogueRunner"):
		dialogue = ClassDB.instantiate("CangHaiDialogueRunner")
	else:
		dialogue = Fb.FbDialogueRunner.new()
	if dialogue != null:
		dialogue.name = "DialogueRunner"
		add_child(dialogue)
		if dialogue.has_method("setup"):
			dialogue.setup(db)

	print("[Game] 内核: %s | 数据: %s" % ["C++ GDExtension" if using_cpp else "GDScript(兜底)", "OK" if data_ok else "缺失"])


func _connect_quest_signals() -> void:
	for sig in ["quest_accepted", "quest_completed", "quest_ready", "objective_updated"]:
		if quests.has_signal(sig):
			quests.connect(sig, Callable(self, "_on_quest_signal").bind(sig))


func _on_quest_signal(a = null, b = null, c = null) -> void:
	# 信号参数个数不同，统一在这里忽略参数，只转发刷新
	quest_updated.emit()


# =====================================================================
#  剧情动作（对话里的 "action" 字段）
#  支持：accept_quest / complete_quest / report / set_flag / give_item
#        scene / add_silver / heal / chapter_end / flag
# =====================================================================
func run_action(action: String) -> void:
	var a := action.strip_edges()
	if a == "":
		return
	var parts := a.split(":", true)   # true = 允许空串，保留位置
	var verb := parts[0].strip_edges()

	match verb:
		"accept_quest":
			if parts.size() > 1:
				_accept_quest(parts[1].strip_edges())

		"complete_quest":
			if parts.size() > 1:
				_complete_quest(parts[1].strip_edges())

		"report":
			# report:kill:target:count
			if parts.size() > 2:
				var cnt := int(parts[3].strip_edges()) if parts.size() > 3 else 1
				report_event(parts[1].strip_edges(), parts[2].strip_edges(), cnt)

		"set_flag":
			if parts.size() > 1 and gs != null:
				var v := true
				if parts.size() > 2:
					var s := parts[2].strip_edges().to_lower()
					v = not (s == "false" or s == "0" or s == "off")
				gs.set_flag(parts[1].strip_edges(), v)

		"give_item":
			if parts.size() > 1 and gs != null:
				var n := int(parts[2].strip_edges()) if parts.size() > 2 else 1
				gs.add_item(parts[1].strip_edges(), n)
				var it: Dictionary = db.get_item(parts[1].strip_edges()) if db != null else {}
				var nm := String(it.get("name", parts[1].strip_edges()))
				toast("获得 %s ×%d" % [nm, n])

		"battle":
			# 战斗系统已移除。剧情里残留的 action "battle:xxx" 不再进入战斗，
			# 改为把对应剧情标记直接置位，保证老存档/老对话不会卡住流程。
			var bkey := parts[1].strip_edges() if parts.size() > 1 else "default"
			if gs != null:
				match bkey:
					"chicken_dogs":
						gs.set_flag("forest_dogs_done", true)
					"shanzei_zhencha", "forest_ambush":
						gs.set_flag("forest_zhencha_done", true)
					"boss_night":
						gs.set_flag("boss_defeated", true)
			quests.report_event("kill", "yegou", 2)

		"scene":
			if parts.size() > 1:
				goto_scene_key(parts[1].strip_edges())

		"add_silver":
			if parts.size() > 1 and gs != null:
				gs.add_silver(int(parts[1].strip_edges()))

		"heal":
			if gs != null:
				gs.heal_all()

		"chapter_end":
			chapter_end_requested.emit()

		_:
			push_warning("[Game] 未知剧情动作: " + action)


func _accept_quest(qid: String) -> void:
	if quests == null:
		return
	quests.accept_quest(qid)
	var q: Dictionary = db.get_quest(qid) if db != null else {}
	if q.is_empty():
		push_warning("[Game] 接受未知任务: " + qid)
		return
	toast("接受任务：" + String(q.get("name", qid)))
	quest_updated.emit()


func _complete_quest(qid: String) -> void:
	if quests == null:
		return
	var gq := String(quests.get_quest_state(qid))
	# C++ 的 complete_quest 只在 state=="ready" 时生效（见 quest_system.cpp）。
	# 剧情里有些任务（如 main_1 的完整目标链）可能没走满，这里兜底：
	#   - 未接任务 -> 先接
	#   - 目标没满 -> 直接把剩余目标补满，再刷新成 ready
	if gq == "inactive":
		quests.accept_quest(qid)
		gq = String(quests.get_quest_state(qid))
	if gq == "active":
		_force_satisfy_objectives(qid)
		gq = String(quests.get_quest_state(qid))
	if gq == "ready" or gq == "active":
		quests.complete_quest(qid)
	var q: Dictionary = db.get_quest(qid) if db != null else {}
	toast("任务完成：" + String(q.get("name", qid)))
	quest_updated.emit()


## 把任务的未完成目标按 JSON 里的 count 全部补齐（用于剧情强制推进）
func _force_satisfy_objectives(qid: String) -> void:
	if quests == null or db == null:
		return
	var q: Dictionary = db.get_quest(qid)
	if q.is_empty():
		return
	for o in q.get("objectives", []):
		var od: Dictionary = o
		var kind := String(od.get("kind", ""))
		var target := String(od.get("target", ""))
		var need := int(od.get("count", 1))
		if kind == "" or target == "":
			continue
		if kind == "flag":
			if gs != null:
				gs.set_flag(target, true)
			quests.report_event("flag", target, 1)
		else:
			# 先补到 need，再多报 1 次确认封顶
			quests.report_event(kind, target, maxi(1, need))


## 上报任务事件（kill / collect / talk / flag / visit）
func report_event(kind: String, target: String, count: int = 1) -> void:
	if quests == null:
		return
	quests.report_event(kind, target, count)


# =====================================================================
#  场景切换
# =====================================================================
const SCENE_PATHS := {
	"title": "res://scenes/Title.tscn",
	"intro": "res://scenes/Intro.tscn",
	"main": "res://scenes/Main.tscn",
	"village": "res://scenes/village/Village.tscn",
	"inn_interior": "res://scenes/inn/InnInterior.tscn",
	"herb_interior": "res://scenes/herb/HerbInterior.tscn",
	"liubo_home": "res://scenes/home/LiuboHome.tscn",
	"smithy": "res://scenes/smith/Smithy.tscn",
	"forest": "res://scenes/village/Forest.tscn",
	"shrine": "res://scenes/village/Shrine.tscn",
	"chapter_end": "res://scenes/ui/ChapterEnd.tscn",
}


func goto_scene_key(key: String, spawn: String = "") -> void:
	if not SCENE_PATHS.has(key):
		push_warning("[Game] 未知场景 key: " + key)
		return
	next_spawn = spawn
	current_scene_key = key
	_goto_path(String(SCENE_PATHS[key]))


func goto_scene(path: String, spawn: String = "") -> void:
	if spawn != "":
		next_spawn = spawn
	_goto_path(path)


func _goto_path(path: String) -> void:
	if _switch_lock:
		return
	if not ResourceLoader.exists(path):
		push_error("[Game] 场景不存在: " + path)
		return
	_switch_lock = true
	await _fade_to(1.0, 0.30)
	get_tree().change_scene_to_file(path)
	# 等两帧让新场景 _ready 跑完
	await get_tree().process_frame
	await get_tree().process_frame
	await _fade_to(0.0, 0.35)
	_switch_lock = false


# =====================================================================
#  遭遇 / 实时战斗配置
# =====================================================================
## 每个遭遇 -> 出哪些敌人 + 胜利后置位的 flag + 要上报的任务目标。
## 战斗形式和旧回合制不同：敌人直接出现在大世界里，玩家走位 + J/K/L 出招。
var post_dialogue: String = ""


func get_encounter_config(encounter_key: String) -> Dictionary:
	var cfgs := {
		"chicken_dogs": {
			"enemies": ["yegou", "yegou"],
			"flag": "forest_dogs_done",
			"report": ["kill", "yegou", 2],
			"title": "林间野狗",
		},
		"shanzei_zhencha": {
			"enemies": ["shanzei_zhencha"],
			"flag": "forest_zhencha_done",
			"report": ["kill", "shanzei_zhencha", 2],
			"title": "山道斥候",
		},
		"forest_ambush": {
			"enemies": ["shanzei_zhencha", "yegou"],
			"flag": "forest_ambush_done",
			"report": ["kill", "shanzei_zhencha", 1],
			"title": "林道伏击",
		},
		"boss_night": {
			"enemies": ["shanzei_toumu"],
			"flag": "boss_defeated",
			"report": ["kill", "shanzei_toumu", 1],
			"title": "夜袭·独眼豹",
		},
	}
	return cfgs.get(encounter_key, {})


func has_encounter(encounter_key: String) -> bool:
	return not get_encounter_config(encounter_key).is_empty()


## 实时战斗胜利结算：置位 flag + 上报任务 + 弹提示
func on_encounter_won(encounter_key: String) -> void:
	var cfg := get_encounter_config(encounter_key)
	if cfg.is_empty():
		return
	if gs != null and cfg.has("flag"):
		gs.set_flag(String(cfg["flag"]), true)
	if quests != null:
		if cfg.has("flag"):
			# flag 类任务目标要靠 report_event("flag", ...) 才会刷新
			quests.report_event("flag", String(cfg["flag"]), 1)
		if cfg.has("report") and Array(cfg["report"]).size() >= 3:
			var r: Array = cfg["report"]
			quests.report_event(String(r[0]), String(r[1]), int(r[2]))
	quest_updated.emit()


## 兼容旧调用点（森林 / 村庄仍会调 resolve_encounter）。
## 现在它不再"直接判定打赢"，而是要求宿主世界启动实时战斗。
## 返回 true 表示已经开始战斗，调用方应等待回调。
func resolve_encounter(encounter_key: String) -> bool:
	var cfg := get_encounter_config(encounter_key)
	if cfg.is_empty():
		return false
	_pending_encounter = encounter_key
	return true


var _pending_encounter: String = ""


func take_pending_encounter() -> String:
	var k := _pending_encounter
	_pending_encounter = ""
	return k


## BOSS 夜袭收尾：打赢后播 boss_after 并回村结算
func finish_boss_encounter() -> void:
	on_encounter_won("boss_night")
	post_dialogue = "boss_after"
	next_spawn = "center"
	current_scene_key = "village"
	_goto_path(String(SCENE_PATHS["village"]))


## 章节结算：进入 ChapterEnd 场景
func finish_chapter() -> void:
	if gs != null:
		gs.set_flag("chapter1_complete", true)
	save_game(1)
	current_scene_key = "chapter_end"
	_goto_path("res://scenes/ui/ChapterEnd.tscn")


# =====================================================================
#  存档
# =====================================================================
func save_game(slot: int = 1) -> bool:
	if gs == null:
		return false
	var data := {
		"version": 1,
		"player_name": player_name,
		"game_state": gs.to_dict(),
		"quests": quests.to_dict() if quests != null and quests.has_method("to_dict") else {},
		"scene_key": current_scene_key,
	}
	var path := SAVE_FMT % slot
	var f := FileAccess.open(path, FileAccess.WRITE)
	if f == null:
		push_error("[Game] 无法写入存档: " + path)
		return false
	f.store_string(JSON.stringify(data, "\t"))
	f.close()
	toast("已保存")
	return true


func has_save(slot: int = 1) -> bool:
	return FileAccess.file_exists(SAVE_FMT % slot)


func load_game(slot: int = 1) -> bool:
	var path := SAVE_FMT % slot
	if not FileAccess.file_exists(path):
		return false
	var txt := FileAccess.get_file_as_string(path)
	var j := JSON.new()
	if j.parse(txt) != OK:
		push_error("[Game] 存档损坏")
		return false
	var data: Variant = j.data
	if not (data is Dictionary):
		return false
	if gs != null and data.get("game_state") is Dictionary:
		gs.from_dict(data["game_state"])
	if quests != null and quests.has_method("from_dict") and data.get("quests") is Dictionary:
		quests.from_dict(data["quests"])
	player_name = String(data.get("player_name", "沈青崖"))
	# 恢复存档时所在场景。save_game() 已经写了 scene_key，这里必须读回来，
	# 否则读档后 current_scene_key 停留在 ""，title.gd 只能退化成"回村"。
	if data.get("scene_key") is String:
		current_scene_key = String(data["scene_key"])
	quest_updated.emit()
	toast("已读档")
	return true


# =====================================================================
#  UI：淡入淡出层 / 顶部飘字
# =====================================================================
## HD-2D 后期处理层（景深 + 暖调 + 暗角 + 顶部体积光）。
## 挂成 autoload 的子节点，跨场景常驻；layer=50 夹在世界(0)/WorldUI(40)
## 之上、HUD(60) 之下 —— 界面文字不会被景深糊掉。
func _build_postfx() -> void:
	var script := load("res://scripts/core/postfx.gd")
	if script == null:
		return
	_postfx = CanvasLayer.new()
	_postfx.name = "PostFX"
	_postfx.set_script(script)
	add_child(_postfx)


func _build_fade() -> void:
	_fade_layer = CanvasLayer.new()
	_fade_layer.name = "FadeLayer"
	_fade_layer.layer = 128
	add_child(_fade_layer)
	_fade = ColorRect.new()
	_fade.name = "FadeCover"
	_fade.color = Color(0, 0, 0, 0)
	_fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_fade.set_anchors_preset(Control.PRESET_FULL_RECT)
	if _fade.has_method("set_anchors_and_offsets_preset"):
		_fade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_fade_layer.add_child(_fade)


func _fade_to(alpha: float, dur: float) -> void:
	if _fade == null:
		return
	if is_equal_approx(_fade.color.a, alpha):
		return
	var tw := create_tween()
	tw.tween_property(_fade, "color:a", alpha, dur)
	await tw.finished


## 立即设置遮罩透明度（无补间），供工具/调试使用
func set_fade_immediate(alpha: float) -> void:
	if _fade != null:
		_fade.color.a = alpha


func _build_toast() -> void:
	_toast_layer = CanvasLayer.new()
	_toast_layer.name = "ToastLayer"
	_toast_layer.layer = 120
	add_child(_toast_layer)


## 顶部飘字（任务提示 / 获得物品）
func toast(text: String, color: Color = Util.GOLD) -> void:
	notify.emit(text)
	if _toast_layer == null:
		return
	var holder := Control.new()
	holder.mouse_filter = Control.MOUSE_FILTER_IGNORE
	holder.set_anchors_preset(Control.PRESET_FULL_RECT)
	_toast_layer.add_child(holder)

	var l := Util.label(text, 22, color)
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.set_anchors_preset(Control.PRESET_CENTER_TOP)
	l.position = Vector2(-400, 96)
	l.size = Vector2(800, 34)
	holder.add_child(l)

	var bg := ColorRect.new()
	bg.color = Color(0, 0, 0, 0.55)
	bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	bg.position = Vector2(-220, -8)
	bg.size = Vector2(440, 50)
	l.add_child(bg)
	l.move_child(bg, 0)

	var tw := holder.create_tween()
	tw.set_parallel(true)
	tw.tween_property(l, "position:y", l.position.y - 26.0, 1.5)
	tw.tween_property(l, "modulate:a", 0.0, 0.7).set_delay(0.9)
	tw.chain().tween_callback(holder.queue_free)
	# 兜底：tween 出错也不留下垃圾节点
	get_tree().create_timer(2.2).timeout.connect(func() -> void:
		if is_instance_valid(holder):
			holder.queue_free())
