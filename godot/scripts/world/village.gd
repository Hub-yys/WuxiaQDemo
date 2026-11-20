extends "res://scripts/world/world_base.gd"
## 梧桐村：Demo 的核心地图。
## 程序化铺草地 + 一条南北土路 + 广场石板，手摆房子/树/篱笆/水井。
## NPC 位置来自 data/npcs.json（12,10 柳伯 / 16,17 阿禾 / 25,11 小二 / 32,18 老铁 / 8,21 药婆）。
## 注意：TILE / _transitioning 等成员已在 world_base.gd 定义，子类不能重复声明。

# 布局常量（格子坐标）
const MAP_W := 40
const MAP_H := 30
const ROAD_X := 18          # 主路所在列
const PLAZA := Rect2i(14, 18, 11, 7)   # 村中央广场（石板）

var _plaza_cleared := false


func _default_ground() -> String:
	return "grass"


func _scene_display_name() -> String:
	var g := get_node_or_null("/root/Game")
	if g != null and g.gs != null and g.gs.get_flag("night_started"):
		return "梧桐村 · 夜"
	return "梧桐村"


func scene_key() -> String:
	return "village"


func _configure_map() -> void:
	map_w = MAP_W
	map_h = MAP_H
	world_seed = 20240501
	# 出生点尽量落在村子中心，一进村就能看见 NPC（否则摄像机在村口，NPC 全在屏幕外）
	# 注意：y 要避开广场上的水井（well 在 21 行，贴图向上延伸 2 格），
	# 否则一进村主角就被井挡住半截。
	# 同时 y 不能太靠南，否则 NPC（10~15 行）会跑到屏幕上缘之外。
	spawns = {
		"start": Vector2(21 * TILE + 32, 19 * TILE),          # 广场东南：井在右上、NPC 在上方，都在视野内
		"shrine": Vector2(15 * TILE + 32, 6 * TILE),          # 破庙前（北）
		"center": Vector2(21 * TILE + 32, 19 * TILE),         # 广场东南
		"forest": Vector2(ROAD_X * TILE + 32, 3 * TILE),      # 村后树林口（北）
	}


# ---------------------------------------------------------------------
#  地图布局
# ---------------------------------------------------------------------
func _build_world(g: Node2D) -> void:
	g.configure(MAP_W, MAP_H, "grass", world_seed)

	# --- 主路：南北向土路（ROAD_X 附近 3 格宽）---
	for y in MAP_H:
		for dx in range(-1, 2):
			var x: int = ROAD_X + dx
			if x < 0 or x >= MAP_W:
				continue
			g.overrides[Vector2i(x, y)] = "dirt"

	# --- 东西向支路：从主路通往东西两侧的房子 ---
	for x in range(6, 34):
		if x >= ROAD_X - 1 and x <= ROAD_X + 1:
			continue
		if x % 2 == 0:
			continue
		g.overrides[Vector2i(x, 13)] = "dirt"
		g.overrides[Vector2i(x, 12)] = "dirt"

	# --- 村中央广场：石板 ---
	for yy in range(PLAZA.position.y, PLAZA.position.y + PLAZA.size.y):
		for xx in range(PLAZA.position.x, PLAZA.position.x + PLAZA.size.x):
			g.overrides[Vector2i(xx, yy)] = "stone"

	# --- 村口水塘（西南角）---
	for yy in range(23, 27):
		for xx in range(5, 11):
			g.overrides[Vector2i(xx, yy)] = "water_%d" % ((xx + yy) % 3)

	# --- 北面村后树林入口：暗草 ---
	for yy in range(0, 3):
		for xx in range(10, 28):
			g.overrides[Vector2i(xx, yy)] = "grass_dark"

	# --- 地图边缘围墙（不可走的深色草地 + 树）---
	for x in MAP_W:
		g.overrides[Vector2i(x, 0)] = "grass_dark"
		g.overrides[Vector2i(x, MAP_H - 1)] = "grass_dark"
	for y in MAP_H:
		g.overrides[Vector2i(0, y)] = "grass_dark"
		g.overrides[Vector2i(MAP_W - 1, y)] = "grass_dark"

	_place_buildings(g)
	_place_nature(g)


func _place_buildings(g: Node2D) -> void:
	# 主建筑：用 deco/ 下的新版房屋（灰瓦 + 白墙 + 木格窗 + 红灯笼）
	g.add_prop("house_wall_1", Vector2(8 * TILE, 15 * TILE), 1.0, Vector2(150, 60))
	g.add_prop("house_inn", Vector2(25 * TILE, 16 * TILE), 1.0, Vector2(170, 62))
	g.add_prop("house_wall_2", Vector2(29 * TILE, 22 * TILE), 1.0, Vector2(140, 58))
	g.add_prop("house_wall_1", Vector2(5 * TILE, 20 * TILE), 0.92, Vector2(140, 56))
	g.add_prop("shrine", Vector2(15 * TILE, 3 * TILE), 1.0, Vector2(140, 55))
	# 水井
	g.add_prop("well", Vector2(19 * TILE + 16, 21 * TILE + 20), 1.0, Vector2(56, 40))


func _place_nature(g: Node2D) -> void:
	"""树 / 石头 / 草丛 / 花 —— 密铺，营造参考图那种繁茂感"""

	# --- 村后树林边缘（北侧一排树，视觉上"北边是树林"）---
	var tree_x := [10, 12, 14, 18, 21, 24, 27, 30, 33]
	for i in tree_x.size():
		var tx: int = tree_x[i]
		var ty := 3 + (i % 3)
		var nm := "tree_green_1" if i % 3 == 0 else ("tree_green_2" if i % 3 == 1 else "tree_blossom")
		g.add_prop(nm, Vector2(tx * TILE + 20, ty * TILE), 1.0, Vector2(46, 30))

	# --- 村内散树 ---
	var inner := [
		Vector2(3 * TILE, 8 * TILE), Vector2(6 * TILE, 6 * TILE),
		Vector2(34 * TILE, 8 * TILE), Vector2(33 * TILE, 26 * TILE),
		Vector2(4 * TILE, 26 * TILE), Vector2(23 * TILE, 7 * TILE),
		Vector2(11 * TILE, 27 * TILE), Vector2(28 * TILE, 11 * TILE),
	]
	for i in inner.size():
		var nm2 := "tree_blossom" if i % 4 == 3 else ("tree_green_2" if i % 2 else "tree_green_1")
		g.add_prop(nm2, inner[i], 0.92, Vector2(42, 28))

	# --- 石头 ---
	g.add_prop("rock_big_1", Vector2(2 * TILE, 12 * TILE), 1.0, Vector2(60, 30))
	g.add_prop("rock_big_1", Vector2(36 * TILE, 18 * TILE), 0.9, Vector2(56, 28))
	g.add_prop("rock_small_1", Vector2(14 * TILE, 24 * TILE), 1.0, Vector2(34, 18))
	g.add_prop("rock_small_1", Vector2(31 * TILE, 6 * TILE), 0.9, Vector2(30, 16))
	g.add_prop("pebbles", Vector2(16 * TILE, 17 * TILE), 1.0, Vector2(0, 0))
	g.add_prop("pebbles", Vector2(24 * TILE, 24 * TILE), 0.9, Vector2(0, 0))

	# --- 杂物 ---
	g.add_prop("barrel", Vector2(12 * TILE, 16 * TILE), 1.0, Vector2(26, 16))
	g.add_prop("barrel", Vector2(28 * TILE + 20, 18 * TILE), 1.0, Vector2(26, 16))
	g.add_prop("crate", Vector2(10 * TILE, 18 * TILE), 1.0, Vector2(30, 18))
	g.add_prop("crate", Vector2(26 * TILE + 30, 20 * TILE), 0.9, Vector2(28, 16))
	g.add_prop("haystack", Vector2(7 * TILE, 24 * TILE), 1.0, Vector2(38, 20))
	g.add_prop("haystack", Vector2(32 * TILE, 24 * TILE), 0.9, Vector2(34, 18))

	# --- 篱笆 ---
	for i in 7:
		g.add_prop("fence", Vector2((20 + i) * TILE, 26 * TILE), 1.0, Vector2(58, 22))
	for i in 4:
		g.add_prop("fence", Vector2(19 * TILE, (27 + i) * TILE), 1.0, Vector2(20, 58))

	# --- 草丛：全图密铺（参考图繁茂感的关键）---
	var rng := RandomNumberGenerator.new()
	rng.seed = 20240501
	var placed := 0
	var tries := 0
	while placed < 130 and tries < 900:
		tries += 1
		var cx := rng.randi_range(1, MAP_W - 2)
		var cy := rng.randi_range(3, MAP_H - 2)
		var cell := Vector2i(cx, cy)
		if g.overrides.has(cell):
			continue
		var px := Vector2(cx * TILE + rng.randf() * TILE, cy * TILE + rng.randf() * TILE)
		if px.distance_to(Vector2(21 * TILE + 32, 19 * TILE)) < TILE * 2.2:
			continue
		var nm3: String = ["tuft_1", "tuft_2", "tuft_3"][rng.randi_range(0, 2)]
		g.add_prop(nm3, px, rng.randf_range(0.75, 1.15), Vector2(0, 0))
		placed += 1

	# --- 花丛 ---
	var placed2 := 0
	var tries2 := 0
	while placed2 < 46 and tries2 < 500:
		tries2 += 1
		var fx := rng.randi_range(1, MAP_W - 2)
		var fy := rng.randi_range(4, MAP_H - 2)
		if g.overrides.has(Vector2i(fx, fy)):
			continue
		var px2 := Vector2(fx * TILE + rng.randf() * TILE, fy * TILE + rng.randf() * TILE)
		var fn: String = ["flower_yellow", "flower_white", "flower_mix"][rng.randi_range(0, 2)]
		g.add_prop(fn, px2, rng.randf_range(0.70, 1.05), Vector2(0, 0))
		placed2 += 1

	print("[Village] 装饰：草丛 %d / 花丛 %d" % [placed, placed2])


# ---------------------------------------------------------------------
#  额外物件 / 触发区
# ---------------------------------------------------------------------
func _build_extras() -> void:
	super._build_extras()

	# 去破庙
	add_interactable(
		Vector2(ROAD_X * TILE + 32, 4 * TILE + 40),
		"forest_sign", "[E] 破庙", Color(0.55, 0.42, 0.42), "box")
	_add_shrine_gate()

	# 村后树林入口（北）
	add_area_trigger(
		Rect2(Vector2(12 * TILE, 0), Vector2(14 * TILE, 1.6 * TILE)),
		_enter_forest)

	# 初始化 NPC 对话状态
	for n in npcs.values():
		if is_instance_valid(n):
			_refresh_npc_dialogue(n)

	# 夜袭检查
	_check_night()


func _add_shrine_gate() -> void:
	add_area_trigger(
		Rect2(Vector2(13 * TILE, 2 * TILE), Vector2(8 * TILE, TILE)),
		_enter_shrine)


func _enter_forest() -> void:
	if _transitioning:
		return
	var g := get_node_or_null("/root/Game")
	if g == null:
		return
	_transitioning = true
	g.goto_scene_key("forest", "from_village")


func _enter_shrine() -> void:
	if _transitioning:
		return
	var g := get_node_or_null("/root/Game")
	if g == null:
		return
	_transitioning = true
	g.goto_scene_key("shrine", "start")


# ---------------------------------------------------------------------
#  剧情推进（进入场景时按优先级检查）
#
#  状态机：
#   1. 没醒过          -> intro_shrine（首次在村里醒来其实是 Shrine 播，这里兜底）
#   2. main_1 已交付   且 没开始夜袭 -> night_attack（内部 next 到 boss_before）
#   3. boss_defeated  但 没播 chapter_end 对话 -> chapter_end
#   4. chapter1_complete -> 章节结算卡
# ---------------------------------------------------------------------
var _story_started := false


func _check_night() -> void:
	if _story_started:
		return
	_story_started = true

	var g := get_node_or_null("/root/Game")
	if g == null or g.gs == null or g.quests == null:
		return

	# 1) 未醒
	if not g.gs.get_flag("awakened"):
		await get_tree().create_timer(0.5).timeout
		start_dialogue("intro_shrine")
		return

	# 4) 章节已完 -> 结算卡
	if g.gs.get_flag("chapter1_complete"):
		await get_tree().create_timer(0.4).timeout
		_show_chapter_end_direct()
		return

	# 3) BOSS 已败 -> 战后对话（boss_after 的 next 是 chapter_end）
	if g.gs.get_flag("boss_defeated"):
		await get_tree().create_timer(0.5).timeout
		if g.quests.get_quest_state("main_2") != "completed":
			start_dialogue("boss_after", Callable(self, "_on_boss_after_done"))
		else:
			_on_boss_after_done()
		return

	# 2) 主线1 已完成 -> 夜袭
	var boss_pending: bool = bool(g.gs.get_flag("night_started"))
	if not boss_pending and not g.gs.get_flag("boss_defeated"):
		var m1 := String(g.quests.get_quest_state("main_1"))
		if m1 == "completed":
			await get_tree().create_timer(1.0).timeout
			start_dialogue("night_attack")


## boss_after 对话结束后：确保任务结算，然后播章节结语
func _on_boss_after_done() -> void:
	var g := get_node_or_null("/root/Game")
	if g == null or g.gs == null:
		return
	if not g.gs.get_flag("chapter1_complete"):
		start_dialogue("chapter_end", Callable(self, "_on_chapter_end_dialogue_done"))
	else:
		_on_chapter_end_dialogue_done()


func _on_chapter_end_dialogue_done() -> void:
	var g := get_node_or_null("/root/Game")
	if g != null and g.has_method("finish_chapter"):
		g.finish_chapter()
	else:
		_show_chapter_end_direct()


func _show_chapter_end_direct() -> void:
	var script := load("res://scripts/ui/chapter_end.gd")
	if script == null:
		return
	var layer := CanvasLayer.new()
	layer.name = "ChapterEndLayer"
	layer.layer = 100
	add_child(layer)
	var inst := Control.new()
	inst.set_script(script)
	inst.set_anchors_preset(Control.PRESET_FULL_RECT)
	if inst.has_method("set_anchors_and_offsets_preset"):
		inst.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	layer.add_child(inst)


# ---------------------------------------------------------------------
#  夜袭处理：对话里 action battle:boss_night 会发 battle_requested
# ---------------------------------------------------------------------
func _ready() -> void:
	super._ready()
	var g := get_node_or_null("/root/Game")
	if g != null and g.has_signal("battle_requested"):
		if not g.battle_requested.is_connected(_on_battle_requested):
			g.battle_requested.connect(_on_battle_requested)
	# 夜晚氛围：在 _build_world 时已按 flag 决定，这里只在切到夜晚时补一次压暗
	_apply_night_tint()


## 夜幕：整体压暗 + 暖色火光，营造"夜袭"氛围
func _apply_night_tint() -> void:
	var g := get_node_or_null("/root/Game")
	if g == null or g.gs == null:
		return
	if not g.gs.get_flag("night_started"):
		return
	if g.gs.get_flag("chapter1_complete"):
		return

	var layer := CanvasLayer.new()
	layer.name = "NightLayer"
	layer.layer = 5
	add_child(layer)

	# 深蓝夜色覆盖（用 blend 的 modulate 更自然）
	var tint := ColorRect.new()
	tint.color = Color(0.06, 0.10, 0.26, 0.52)
	tint.set_anchors_preset(Control.PRESET_FULL_RECT)
	if tint.has_method("set_anchors_and_offsets_preset"):
		tint.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	tint.mouse_filter = Control.MOUSE_FILTER_IGNORE
	layer.add_child(tint)

	# 几处火把光晕（暖色圆）
	for i in 5:
		var glow := _make_glow(Vector2(200 + i * 230, 260 + (i % 3) * 130), 150.0,
				Color(1.0, 0.62, 0.24, 0.30))
		layer.add_child(glow)
		# 呼吸闪烁
		var tw := create_tween().set_loops()
		tw.tween_property(glow, "modulate:a", 0.65, 0.7 + i * 0.12)
		tw.tween_property(glow, "modulate:a", 1.0, 0.7 + i * 0.12)


func _make_glow(center: Vector2, radius: float, c: Color) -> Node2D:
	var n := Node2D.new()
	n.position = center
	var poly := Polygon2D.new()
	var pts := PackedVector2Array()
	for i in 24:
		var a := TAU * float(i) / 24.0
		pts.append(Vector2(cos(a), sin(a)) * radius)
	poly.polygon = pts
	poly.color = c
	n.add_child(poly)
	return n


func _on_battle_requested(key: String) -> void:
	var g := get_node_or_null("/root/Game")
	if g == null:
		return
	# 清掉待处理标记，避免回来时重复触发
	g.pending_battle = ""
	_transitioning = true
	g.set_meta("battle_key", key)
	g.goto_scene_key("battle")
	g.current_scene_key = "battle"
