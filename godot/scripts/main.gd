extends Node
## 游戏入口（run/main_scene）。
## 职责：注入全局 HUD、决定开局显示标题还是直接进村、提供章节结算转场。
## 真正的状态都在 autoload `Game` 里，这个节点只做"导演"。

const Util = preload("res://scripts/core/util.gd")

const TITLE_SCENE := "res://scenes/Title.tscn"
const INTRO_SCENE := "res://scenes/Intro.tscn"
const VILLAGE_SCENE := "res://scenes/village/Village.tscn"
const CHAPTER_END_SCENE := "res://scenes/ui/ChapterEnd.tscn"

var hud: CanvasLayer
var _boot_done := false


func _ready() -> void:
	# Main 是启动场景：先把它自己变成一个"透明容器"，
	# 立刻切到 Title（有淡入淡出），Title 点击开始后再进村。
	# 用 call_deferred 保证 autoload Game 已就绪。
	call_deferred("_boot")


func _boot() -> void:
	if _boot_done:
		return
	_boot_done = true

	var g := get_node_or_null("/root/Game")
	if g == null:
		push_error("[Main] autoload Game 不存在！请检查 project.godot")
		_fallback_direct_goto()
		return

	# 数据坏了也不要直接黑屏：给个提示但仍可进入
	if not bool(g.data_ok):
		push_warning("[Main] 数据不完整，进入降级模式: " + String(g.db_error))

	# 连章节结算请求
	if g.has_signal("chapter_end_requested"):
		if not g.chapter_end_requested.is_connected(_on_chapter_end_requested):
			g.chapter_end_requested.connect(_on_chapter_end_requested)

	_build_hud()

	# 有存档 → 仍显示标题（标题里有"继续"）
	g.current_scene_key = "title"
	g.goto_scene(TITLE_SCENE)


func _fallback_direct_goto() -> void:
	if ResourceLoader.exists(VILLAGE_SCENE):
		get_tree().change_scene_to_file(VILLAGE_SCENE)


# ---------------------------------------------------------------------
#  全局 HUD（跨场景常驻：气血/内力/银两/等级）
# ---------------------------------------------------------------------
func _build_hud() -> void:
	if hud != null and is_instance_valid(hud):
		return
	var script := load("res://scripts/ui/hud.gd")
	if script == null:
		return
	hud = CanvasLayer.new()
	hud.name = "HUD"
	hud.layer = 60
	hud.set_script(script)
	add_child(hud)

	# 调试叠加层：按 F1 显示「能不能动 / 输入向量 / 速度 / 被谁冻住」
	var dscript := load("res://scripts/ui/debug_overlay.gd")
	if dscript != null:
		var dbg := CanvasLayer.new()
		dbg.name = "DebugOverlay"
		dbg.set_script(dscript)
		add_child(dbg)


func _on_chapter_end_requested() -> void:
	_play_chapter_end()


func _play_chapter_end() -> void:
	if not ResourceLoader.exists(CHAPTER_END_SCENE):
		return
	var g := get_node_or_null("/root/Game")
	if g != null:
		g.current_scene_key = "chapter_end"
		# 走淡出再切
		get_tree().change_scene_to_file(CHAPTER_END_SCENE)
	else:
		get_tree().change_scene_to_file(CHAPTER_END_SCENE)
